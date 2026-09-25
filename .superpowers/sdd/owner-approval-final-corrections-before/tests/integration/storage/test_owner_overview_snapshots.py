from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.actions import DiagnosticActionDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.adapters.sqlcipher import owner_overview_snapshots as snapshots
from tuntun_core.adapters.sqlcipher.action_proposal_crypto import ActionProposalCrypto
from tuntun_core.adapters.sqlcipher.action_repositories import action_repository_facades
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.data_lifecycle import (
    _close_profile_deletion_inventories,
)
from tuntun_core.adapters.sqlcipher.owner_overview_snapshots import (
    OverviewSnapshot,
    OverviewSubject,
    overview_snapshot_from_data,
    select_owner_overview,
)
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import (
    PreparedMutationDisplayCipher,
)
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.mutations import MappedOwnerMutation, MutationCoordinator
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import ApprovalEvidenceCommitments
from tuntun_core.services.actions.evidence import ActionSourceEvidenceService
from tuntun_core.services.actions.proposals import ProposalContext
from tuntun_core.services.actions.provenance import ActionProposalProvenance
from tuntun_core.services.actions.source_receipts import AuditActionSourceReceiptService
from tuntun_core.services.auth.persistence import PreparedMutationRecord
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

from tests.integration.actions import test_external_execution as external_support
from tests.integration.actions.test_action_repository import (
    _claim_factory,
    _confirmed_consumed_grant,
    _persisted,
    _proposal_authority_service,
    _receipt,
)
from tests.integration.actions.test_external_execution import (
    _build_environment,
    _ProposalAuditMapper,
    _RecordingAudit,
)
from tests.integration.storage import test_owner_metadata_views as support

metadata_runtime = support.runtime
pytestmark = pytest.mark.asyncio


def _approval_closures(runtime: Any) -> ApprovalClosureHistory:
    signer = ApprovalEvidenceCommitments(PrivateCommitmentService(runtime.keys.action_parameters))
    return ApprovalClosureHistory(
        evidence=ApprovalEvidenceRepository(commitments=signer),
        commitments=signer,
    )


class _ChronologyMapper:
    def __init__(self, mapped: MappedOwnerMutation) -> None:
        self.mapped = mapped

    def intent_commitment(self, context, idempotency_key, intent):
        del context, idempotency_key, intent
        return self.mapped.intent_commitment

    async def map_in_uow(self, uow, context, intent, idempotency_key):
        del uow, context, intent, idempotency_key
        return self.mapped

    async def review_in_uow(self, uow, context, intent, action):
        del uow, context, intent, action
        return None


class _AdvancingProposals:
    def __init__(self, delegate: Any, clock: Any) -> None:
        self.delegate = delegate
        self.clock = clock

    async def stage_in_uow(self, uow, draft, context):
        self.clock.advance(timedelta(seconds=1))
        return await self.delegate.stage_in_uow(uow, draft, context)

    async def reload_validated_in_uow(self, uow, proposal_id):
        return await self.delegate.reload_validated_in_uow(uow, proposal_id)


class _Ids:
    @staticmethod
    def uuid4():
        return uuid4()


class _UnusedProviderSource:
    async def require_persisted_scope_in_uow(self, *args, **kwargs):
        del args, kwargs
        raise AssertionError("provider evidence is not used for an admin proposal")


class _PauseAfterExternalDispatch:
    def __init__(self, delegate: Any) -> None:
        self.delegate = delegate
        self.completed = asyncio.Event()
        self.release = asyncio.Event()

    async def execute_in_uow(self, uow: object, proposal_id: UUID, grant_id: UUID) -> object:
        return await self.delegate.execute_in_uow(uow, proposal_id, grant_id)

    async def complete_post_commit(self, claim_id: UUID) -> object:
        receipt = await self.delegate.complete_post_commit(claim_id)
        self.completed.set()
        await self.release.wait()
        return receipt


async def _prepared_pair(
    rt: Any,
    uow: Any,
    sequence: int,
    *,
    expires_delta: timedelta = timedelta(minutes=5),
    state: str = "open",
) -> tuple[Any, PreparedMutationRecord]:
    principal = rt.context.principal
    now = rt.clock.now()
    idempotency_key = uuid4()
    proposal = _persisted(
        rt.household,
        rt.owner,
        principal.admin_session_id,
        idempotency_key=idempotency_key,
        timer_id=uuid4(),
        created_at=now,
        expires_at=now + expires_delta,
    )
    crypto = ActionProposalCrypto(bytes(range(32)), source_key_id="action-parameters-root-test-v1")
    validated = crypto.open(
        proposal.encrypted_draft,
        household_id=proposal.household_id,
        proposal_id=proposal.proposal_id,
    )
    provenance = ActionProposalProvenance(b"p" * 32, key_id="provenance-test-v1")
    attestation = provenance.attach_local(
        validated.draft,
        ProposalContext(
            household_id=proposal.household_id,
            subject_id=proposal.subject_id,
            actor_subject_id=proposal.subject_id,
            session_id=proposal.session_id,
            turn_id=proposal.turn_id,
        ),
        source_receipt_id=proposal.provenance.source_receipt_id,
        origin="admin",
    )
    proposal = replace(
        proposal, origin="admin", subject_authority_generation=1, provenance=attestation
    )
    prepared_id = uuid4()
    display = PreparedMutationDisplayCipher(
        bytes(range(32)),
        source_key_id="overview-snapshot-test-v1",
        household_id=rt.household,
    ).seal(
        f"overview operation {sequence}",
        prepared_mutation_id=prepared_id,
        proposal_id=proposal.proposal_id,
        admin_session_id=principal.admin_session_id,
    )
    prepared = PreparedMutationRecord(
        id=prepared_id,
        admin_session_id=principal.admin_session_id,
        proposal_id=proposal.proposal_id,
        idempotency_key=idempotency_key,
        owner_generation=principal.owner_generation,
        profile_version=principal.profile_version,
        session_version=principal.session_version,
        access_mode="loopback",
        lan_origin_generation=None,
        intent_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="overview-snapshot-test-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        encrypted_display=display,
        state=state,  # type: ignore[arg-type]
        grant_id=None,
        claim_id=None,
        provider_name=None,
        receipt_id=None,
        created_at=now,
        expires_at=now + expires_delta,
        executed_at=None,
    )
    await uow.action_proposals.insert(proposal)
    await uow.prepared_mutations.insert_once_in_uow(prepared, now=now)
    return proposal, prepared


async def test_real_household_totals_do_not_decrypt(metadata_runtime, monkeypatch) -> None:
    rt = metadata_runtime
    support._profile(rt, active=0, revoked=rt.clock.now())

    def forbidden(*args, **kwargs):
        raise AssertionError("overview must not decrypt profile labels")

    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
    rt.statements.clear()
    async with rt.factory() as uow:
        data = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        await uow.rollback()
    result = overview_snapshot_from_data(data)
    assert len(result.subjects) == 2
    assert sum(row.active for row in result.subjects) == 1
    assert result.pending_operation_count == 0
    assert result.next_operation_change_at is None
    selected = "\n".join(rt.statements).lower()
    assert "encrypted_display_label" not in selected
    assert "draft_ciphertext" not in selected
    assert "wrapped_dek" not in selected


async def test_foreign_subjects_are_excluded_and_zero_uuid_is_canonical(
    metadata_runtime,
) -> None:
    rt = metadata_runtime
    zero = UUID(int=0)
    support._profile(rt, subject=zero)
    foreign_household = uuid4()
    with rt.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households "
            "(id,display_label_ciphertext,timezone,created_at) VALUES (?,?,?,?)",
            (
                str(foreign_household),
                b"overview-foreign-household",
                "Asia/Singapore",
                utc_storage(rt.clock.now()),
            ),
        )
    support._profile(rt, household=foreign_household)
    async with rt.factory() as uow:
        data = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        await uow.rollback()
    result = overview_snapshot_from_data(data)
    assert {subject.subject_id for subject in result.subjects} == {rt.owner, zero}


async def test_zero_subject_scope_is_successful_empty_snapshot(migrated_database) -> None:
    household_id = uuid4()
    with migrated_database.engine.connect() as connection:
        result = overview_snapshot_from_data(
            select_owner_overview(connection, household_id, support.auth._NOW)
        )
    assert result == OverviewSnapshot((), 0, None)


@pytest.mark.parametrize("missing", ["proposal", "session"])
async def test_selector_rejects_dangling_operation_join(metadata_runtime, missing: str) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        proposal, prepared = await _prepared_pair(rt, uow, 1)
        await uow.commit()
    with rt.engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA foreign_keys=OFF")
        connection.commit()
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            if missing == "proposal":
                connection.exec_driver_sql(
                    "DELETE FROM action_proposals WHERE id=?", (str(proposal.proposal_id),)
                )
            else:
                connection.exec_driver_sql(
                    "DELETE FROM admin_sessions WHERE id=?",
                    (str(prepared.admin_session_id),),
                )
            with pytest.raises(ValueError, match="operation_binding_invalid"):
                select_owner_overview(connection, rt.household, rt.clock.now())
        finally:
            try:
                connection.exec_driver_sql("ROLLBACK")
                connection.rollback()
            finally:
                connection.exec_driver_sql("PRAGMA foreign_keys=ON")
                connection.commit()
        table = "action_proposals" if missing == "proposal" else "admin_sessions"
        row_id = proposal.proposal_id if missing == "proposal" else prepared.admin_session_id
        assert (
            connection.exec_driver_sql(
                f"SELECT count(*) FROM {table} WHERE id=?", (str(row_id),)
            ).scalar_one()
            == 1
        )
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1


async def test_selector_excludes_fully_linked_foreign_operation_and_rejects_disagreement(
    metadata_runtime,
) -> None:
    rt = metadata_runtime
    foreign_household, foreign_owner, foreign_session = uuid4(), uuid4(), uuid4()
    with rt.engine.begin() as connection:
        connection.exec_driver_sql(
            "INSERT INTO households "
            "(id,display_label_ciphertext,timezone,created_at) VALUES (?,?,?,?)",
            (
                str(foreign_household),
                b"overview-foreign-operation",
                "Asia/Singapore",
                utc_storage(rt.clock.now()),
            ),
        )
    support._profile(rt, household=foreign_household, subject=foreign_owner)
    foreign_principal = rt.context.principal.model_copy(
        update={
            "admin_session_id": foreign_session,
            "household_id": foreign_household,
            "subject_id": foreign_owner,
        }
    )
    support.auth._seed_admin_session(rt.engine, foreign_principal)
    foreign_runtime = SimpleNamespace(
        household=foreign_household,
        owner=foreign_owner,
        context=SimpleNamespace(principal=foreign_principal),
        clock=rt.clock,
    )
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        foreign_proposal, _ = await _prepared_pair(foreign_runtime, uow, 1)
        await uow.commit()
    async with rt.factory() as uow:
        excluded = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        await uow.rollback()
    assert overview_snapshot_from_data(excluded).pending_operation_count == 0

    with rt.engine.connect() as connection:
        original_trigger_sql = connection.exec_driver_sql(
            "SELECT sql FROM sqlite_master WHERE type='trigger' "
            "AND name='action_proposals_session_binding_immutable'"
        ).scalar_one()
        connection.commit()
        connection.exec_driver_sql("BEGIN IMMEDIATE")
        try:
            connection.exec_driver_sql("DROP TRIGGER action_proposals_session_binding_immutable")
            connection.exec_driver_sql(
                "UPDATE action_proposals SET household_id=? WHERE id=?",
                (str(rt.household), str(foreign_proposal.proposal_id)),
            )
            with pytest.raises(ValueError, match="operation_binding_invalid"):
                select_owner_overview(connection, rt.household, rt.clock.now())
        finally:
            connection.exec_driver_sql("ROLLBACK")
            connection.rollback()
        assert connection.exec_driver_sql(
            "SELECT household_id FROM action_proposals WHERE id=?",
            (str(foreign_proposal.proposal_id),),
        ).scalar_one() == str(foreign_household)
        assert (
            connection.exec_driver_sql(
                "SELECT sql FROM sqlite_master WHERE type='trigger' "
                "AND name='action_proposals_session_binding_immutable'"
            ).scalar_one()
            == original_trigger_sql
        )
        assert connection.exec_driver_sql("PRAGMA foreign_keys").scalar_one() == 1


async def test_actual_external_dispatch_counts_before_owner_finalization(
    metadata_runtime,
    monkeypatch,
) -> None:
    rt = metadata_runtime
    monkeypatch.setattr(
        external_support,
        "_OWNER_GENERATION",
        rt.context.principal.owner_generation,
    )
    environment = _build_environment(rt.engine)
    # The reference environment exposes one shared mutable test clock through its
    # proposal service. Align it with the already-persisted owner authority.
    environment.proposals._clock._now = rt.clock.now()
    resource_id, idempotency_key, turn_id = uuid4(), uuid4(), uuid4()
    proposal_context = ProposalContext(
        household_id=rt.household,
        subject_id=rt.owner,
        actor_subject_id=rt.owner,
        session_id=rt.context.principal.admin_session_id,
        turn_id=turn_id,
    )
    draft = DiagnosticActionDraft(
        proposal_id=uuid4(),
        schema_version="1.0",
        action_name="reachy.gesture_test",
        resource_type="reachy",
        resource_id=resource_id,
        parameters_commitment=Commitment(
            algorithm="HMAC-SHA-256",
            key_id="overview-external-parameters-v1",
            value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
        ),
        uncertainty_micros=0,
        expires_at=rt.clock.now() + timedelta(minutes=5),
        idempotency_key=idempotency_key,
        registered_asset_id="fixture-wave-v1",
    )
    intent_commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="overview-external-intent-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    mapped = MappedOwnerMutation(
        draft=draft,
        context=proposal_context,
        resource_scope=f"reachy:{resource_id}",
        intent_commitment=intent_commitment,
        display_text="Run overview external gesture test",
    )
    paused_actions = _PauseAfterExternalDispatch(environment.coordinator)
    coordinator = MutationCoordinator(
        proposals=environment.proposals,
        prepared_display=PreparedMutationDisplayCipher(
            bytes(range(32)),
            source_key_id="overview-external-display-v1",
            household_id=rt.household,
        ),
        mapper=_ChronologyMapper(mapped),
        authority=rt.service,
        clock=rt.clock,
        ids=_Ids(),
        uow_factory=AtomicMutationScope(environment.factory),
        actions=paused_actions,
    )
    task: asyncio.Task[Any] | None = None
    try:
        async with environment.factory() as uow:
            source_receipt_id = await environment.source_receipts.issue_in_uow(
                uow, proposal_context, origin="admin"
            )
            await uow.commit()
        environment.provenance.attach_local(
            draft,
            proposal_context,
            source_receipt_id=source_receipt_id,
            origin="admin",
        )
        prepared = await coordinator.prepare(rt.context, object(), idempotency_key)
        challenge = await environment.authentication.start(
            AuthenticationRequest(
                subject_id=rt.owner,
                binding=prepared.binding,
                requested_assurance=AssuranceLevel.CONFIRMED,
            )
        )
        grant = await environment.authentication.verify(
            AuthenticationResponse(
                challenge_id=challenge.challenge_id,
                response="CONFIRM",
                occurred_at=rt.clock.now(),
            )
        )
        task = asyncio.create_task(
            coordinator.execute(
                rt.context,
                object(),
                idempotency_key,
                grant.grant_id,
            )
        )
        await asyncio.wait_for(paused_actions.completed.wait(), timeout=5)
        async with environment.factory() as uow:
            during_dispatch = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            await uow.rollback()
        snapshot = overview_snapshot_from_data(during_dispatch)
        assert snapshot.pending_operation_count == 1
        assert snapshot.next_operation_change_at is None
        assert len(environment.provider.calls) == 1
        with rt.engine.connect() as connection:
            durable_state = connection.exec_driver_sql(
                "SELECT pm.state,p.status,c.state,p.execution_receipt_id,c.receipt_id "
                "FROM prepared_mutations pm "
                "JOIN action_proposals p ON p.id=pm.proposal_id "
                "JOIN action_execution_claims c ON c.id=pm.claim_id "
                "WHERE pm.id=?",
                (str(prepared.id),),
            ).one()
        assert durable_state[:3] == ("external_pending", "executed", "succeeded")
        assert durable_state[3] == durable_state[4]

        paused_actions.release.set()
        receipt = await asyncio.wait_for(task, timeout=5)
        task = None
        assert receipt.proposal_id == prepared.proposal.draft.proposal_id
    finally:
        paused_actions.release.set()
        try:
            if task is not None:
                await asyncio.wait_for(task, timeout=5)
        finally:
            await environment.factory.aclose()


async def test_selector_returns_exact_detached_snapshot(metadata_runtime) -> None:
    rt = metadata_runtime
    with rt.engine.connect() as tx:
        result = overview_snapshot_from_data(
            select_owner_overview(tx, rt.household, rt.clock.now())
        )
    assert type(result.subjects) is tuple
    assert len(result.subjects) == 1
    assert result.subjects[0].subject_id == rt.owner


@pytest.mark.parametrize("extra_subjects", [0, 15])
async def test_subject_boundaries(metadata_runtime, extra_subjects: int) -> None:
    rt = metadata_runtime
    for _ in range(extra_subjects):
        support._profile(rt)
    async with rt.factory() as uow:
        data = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        await uow.rollback()
    result = overview_snapshot_from_data(data)
    assert len(result.subjects) == extra_subjects + 1


async def test_seventeen_subjects_fail_closed(metadata_runtime) -> None:
    rt = metadata_runtime
    for _ in range(16):
        support._profile(rt)
    async with rt.factory() as uow:
        with pytest.raises(ValueError, match="subject_limit"):
            await uow.run_sync(lambda tx: select_owner_overview(tx, rt.household, rt.clock.now()))
        await uow.rollback()


async def test_open_preparation_counts_until_exact_expiry(metadata_runtime) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        _, prepared = await _prepared_pair(rt, uow, 1)
        await uow.commit()
    async with rt.factory() as uow:
        before = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        exact = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
        )
        await uow.rollback()
    before_snapshot = overview_snapshot_from_data(before)
    exact_snapshot = overview_snapshot_from_data(exact)
    assert before_snapshot.pending_operation_count == 1
    assert before_snapshot.next_operation_change_at == prepared.expires_at
    assert exact_snapshot.pending_operation_count == 0
    assert exact_snapshot.next_operation_change_at is None


async def test_terminal_preparation_is_excluded(metadata_runtime) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        _, prepared = await _prepared_pair(rt, uow, 1)
        await uow.commit()
    async with rt.factory() as uow:
        assert (
            await uow.prepared_mutations.expire_stale_in_uow(now=prepared.expires_at, limit=10) == 1
        )
        await uow.commit()
    async with rt.factory() as uow:
        data = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
        )
        await uow.rollback()
    assert overview_snapshot_from_data(data).pending_operation_count == 0


async def test_old_revoked_session_operation_remains_visible(metadata_runtime) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        await _prepared_pair(rt, uow, 1)
        await uow.commit()
    with rt.engine.begin() as connection:
        connection.exec_driver_sql(
            "UPDATE admin_sessions SET revoked_at=? WHERE id=?",
            (
                utc_storage(rt.clock.now()),
                str(rt.context.principal.admin_session_id),
            ),
        )
    async with rt.factory() as uow:
        data = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        await uow.rollback()
    assert overview_snapshot_from_data(data).pending_operation_count == 1


@pytest.mark.parametrize("count", [128, 129])
async def test_pending_operation_public_bound(metadata_runtime, count: int) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        for sequence in range(count):
            await _prepared_pair(rt, uow, sequence)
        await uow.commit()
    async with rt.factory() as uow:
        if count == 129:
            with pytest.raises(ValueError, match="pending_limit"):
                await uow.run_sync(
                    lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
                )
        else:
            data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
            )
            assert overview_snapshot_from_data(data).pending_operation_count == 128
        await uow.rollback()


async def test_elapsed_open_rows_are_validated_but_not_counted(metadata_runtime) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        for sequence in range(129):
            await _prepared_pair(rt, uow, sequence)
        await uow.commit()
    observed = rt.clock.now() + timedelta(minutes=5)
    async with rt.factory() as uow:
        data = await uow.run_sync(lambda tx: select_owner_overview(tx, rt.household, observed))
        await uow.rollback()
    result = overview_snapshot_from_data(data)
    assert result.pending_operation_count == 0
    assert result.next_operation_change_at is None


async def test_internal_inspection_boundary_is_4096_not_public_pending_bound(
    metadata_runtime,
) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        proposal, prepared = await _prepared_pair(rt, uow, 1)
        await uow.commit()

    def clone_rows(count: int) -> None:
        with rt.engine.begin() as connection:
            proposal_row = dict(
                connection.exec_driver_sql(
                    "SELECT * FROM action_proposals WHERE id=?",
                    (str(proposal.proposal_id),),
                )
                .mappings()
                .one()
            )
            prepared_row = dict(
                connection.exec_driver_sql(
                    "SELECT * FROM prepared_mutations WHERE id=?", (str(prepared.id),)
                )
                .mappings()
                .one()
            )
            proposal_writable = {
                row[1]
                for row in connection.exec_driver_sql("PRAGMA table_xinfo(action_proposals)")
                if row[6] == 0
            }
            prepared_writable = {
                row[1]
                for row in connection.exec_driver_sql("PRAGMA table_xinfo(prepared_mutations)")
                if row[6] == 0
            }
            proposal_columns = tuple(
                column for column in proposal_row if column in proposal_writable
            )
            prepared_columns = tuple(
                column for column in prepared_row if column in prepared_writable
            )
            proposal_values: list[tuple[object, ...]] = []
            prepared_values: list[tuple[object, ...]] = []
            for _ in range(count):
                proposal_id, prepared_id, idempotency_key = uuid4(), uuid4(), uuid4()
                proposal_copy = proposal_row | {
                    "id": str(proposal_id),
                    "idempotency_key": str(idempotency_key),
                }
                prepared_copy = prepared_row | {
                    "id": str(prepared_id),
                    "proposal_id": str(proposal_id),
                    "idempotency_key": str(idempotency_key),
                }
                proposal_values.append(tuple(proposal_copy[column] for column in proposal_columns))
                prepared_values.append(tuple(prepared_copy[column] for column in prepared_columns))
            connection.exec_driver_sql(
                f"INSERT INTO action_proposals ({','.join(proposal_columns)}) "
                f"VALUES ({','.join('?' for _ in proposal_columns)})",
                proposal_values,
            )
            connection.exec_driver_sql(
                f"INSERT INTO prepared_mutations ({','.join(prepared_columns)}) "
                f"VALUES ({','.join('?' for _ in prepared_columns)})",
                prepared_values,
            )

    clone_rows(4095)
    async with rt.factory() as uow:
        bounded = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
        )
        await uow.rollback()
    assert overview_snapshot_from_data(bounded).pending_operation_count == 0
    clone_rows(1)
    async with rt.factory() as uow:
        with pytest.raises(ValueError, match="inspection_limit"):
            await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, prepared.expires_at)
            )
        await uow.rollback()


@pytest.mark.parametrize(
    "terminal_graph",
    [
        "executed",
        "cancelled_pending",
        "cancelled_expired",
        "settled_pending",
        "settled_expired",
    ],
)
async def test_external_pending_is_retained_after_preparation_expiry(
    metadata_runtime, terminal_graph: str
) -> None:
    rt = metadata_runtime
    factory, authentication = _claim_factory(rt.engine)
    try:
        async with factory() as uow:
            proposal, prepared = await _prepared_pair(rt, uow, 1)
            await uow.commit()
        grant_id = await _confirmed_consumed_grant(factory, authentication, proposal)
        async with factory() as uow:
            claim, created = await uow.action_execution_claims.claim(
                proposal_id=proposal.proposal_id,
                grant_id=grant_id,
                provider_name="overview-test",
                now=rt.clock.now(),
            )
            assert created
            await uow.prepared_mutations.mark_external_pending_in_uow(
                prepared.id,
                grant_id,
                claim.claim_id,
                "overview-test",
                now=rt.clock.now(),
            )
            await uow.commit()
        observed = prepared.expires_at + timedelta(seconds=1)
        async with factory() as uow:
            data = await uow.run_sync(lambda tx: select_owner_overview(tx, rt.household, observed))
            await uow.rollback()
        result = overview_snapshot_from_data(data)
        assert result.pending_operation_count == 1
        assert result.next_operation_change_at is None

        if terminal_graph != "executed":
            async with factory() as uow:
                if terminal_graph.startswith("settled"):
                    await uow.action_execution_claims.mark_sent(
                        claim.claim_id, rt.clock.now() + timedelta(milliseconds=500)
                    )
                disposed = await uow.action_execution_claims.dispose_subject_revoked(
                    claim.claim_id, rt.clock.now() + timedelta(seconds=1)
                )
                expected_state = (
                    "settled_subject_revoked"
                    if terminal_graph.startswith("settled")
                    else "cancelled_subject_revoked"
                )
                assert disposed.state == expected_state
                if terminal_graph.endswith("expired"):
                    await uow.run_sync(
                        lambda tx: _close_profile_deletion_inventories(
                            tx,
                            household_id=rt.household,
                            profile_id=rt.owner,
                            actor_id=rt.owner,
                            proposal_id=uuid4(),
                            idempotency_key=uuid4(),
                            now_text=utc_storage(rt.clock.now() + timedelta(seconds=1)),
                            closures=_approval_closures(rt),
                        )
                    )
                await uow.commit()
            if terminal_graph.endswith("expired"):
                with rt.engine.connect() as connection:
                    expired_status = connection.exec_driver_sql(
                        "SELECT status FROM action_proposals WHERE id=?",
                        (str(proposal.proposal_id),),
                    ).scalar_one()
                    legacy_event_rows = tuple(
                        connection.exec_driver_sql(
                            "SELECT record_kind,payload,key_id,mac "
                            "FROM action_approval_event_evidence WHERE request_id=?",
                            (str(proposal.proposal_id),),
                        )
                    )
                assert expired_status == "expired"
                # `_prepared_pair` is intentionally a canonical format-0 fixture. The profile
                # selector still expires its externally claimed action, while closure history
                # must not fabricate a request or backfill an event for it.
                assert legacy_event_rows == ()
            async with factory() as uow:
                revoked_data = await uow.run_sync(
                    lambda tx: select_owner_overview(tx, rt.household, observed)
                )
                await uow.rollback()
            revoked = overview_snapshot_from_data(revoked_data)
            assert revoked.pending_operation_count == 1
            assert revoked.next_operation_change_at is None
            return

        sent_at = rt.clock.now() + timedelta(seconds=1)
        receipt = _receipt(proposal, occurred_at=sent_at + timedelta(seconds=1))
        async with factory() as uow:
            await uow.action_execution_claims.mark_sent(claim.claim_id, sent_at)
            await uow.action_receipts.add_or_get_exact(receipt)
            await uow.action_execution_claims.mark_succeeded(
                claim.claim_id,
                receipt.receipt_id,
                sent_at + timedelta(seconds=2),
            )
            await uow.action_proposals.mark_executed(proposal.proposal_id, receipt.receipt_id)
            await uow.commit()
        async with factory() as uow:
            completed_data = await uow.run_sync(
                lambda tx: select_owner_overview(tx, rt.household, observed)
            )
            await uow.rollback()
        completed = overview_snapshot_from_data(completed_data)
        assert completed.pending_operation_count == 1
        assert completed.next_operation_change_at is None

        async with factory() as uow:
            other_proposal, _ = await _prepared_pair(rt, uow, 2)
            await uow.commit()
        async with factory() as uow:
            assert await uow.prepared_mutations.expire_stale_in_uow(now=observed, limit=10) == 1
            await uow.commit()
        async with factory() as uow:
            other_receipt = _receipt(other_proposal, occurred_at=sent_at + timedelta(seconds=2))
            await uow.action_receipts.add_or_get_exact(other_receipt)
            await uow.commit()
        with rt.engine.begin() as connection:
            connection.exec_driver_sql(
                "UPDATE action_execution_claims SET receipt_id=? WHERE id=?",
                (str(other_receipt.receipt_id), str(claim.claim_id)),
            )
            connection.exec_driver_sql(
                "UPDATE action_proposals SET execution_receipt_id=? WHERE id=?",
                (str(other_receipt.receipt_id), str(proposal.proposal_id)),
            )
        async with factory() as uow:
            with pytest.raises(ValueError, match="external_completion_invalid"):
                await uow.run_sync(lambda tx: select_owner_overview(tx, rt.household, observed))
            await uow.rollback()
    finally:
        await factory.aclose()


async def test_actual_writer_allows_later_proposal_creation_and_longer_expiry(
    metadata_runtime,
) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    idempotency_key = uuid4()
    persisted = _persisted(
        rt.household,
        rt.owner,
        rt.context.principal.admin_session_id,
        idempotency_key=idempotency_key,
        timer_id=uuid4(),
        created_at=rt.clock.now(),
        expires_at=rt.clock.now() + timedelta(minutes=10),
    )
    crypto = ActionProposalCrypto(bytes(range(32)), source_key_id="action-parameters-root-test-v1")
    validated = crypto.open(
        persisted.encrypted_draft,
        household_id=rt.household,
        proposal_id=persisted.proposal_id,
    )
    proposal_context = ProposalContext(
        household_id=rt.household,
        subject_id=rt.owner,
        actor_subject_id=rt.owner,
        session_id=rt.context.principal.admin_session_id,
        turn_id=validated.binding.turn_id,
    )
    claim_authority = _proposal_authority_service(rt.factory, rt.clock, object())
    proposals = claim_authority._proposals
    proposals._audit = _RecordingAudit()
    proposals._audit_mapper = _ProposalAuditMapper()
    source_receipts = AuditActionSourceReceiptService(
        chain_key_id=rt.keys.audit_chain.key_id,
        chain_root=rt.keys.audit_chain.root_key,
        payload_key_id=rt.keys.audit_payload.key_id,
        payload_root=rt.keys.audit_payload.root_key,
        clock=rt.clock,
    )
    proposals._source_evidence = ActionSourceEvidenceService(
        _UnusedProviderSource(), source_receipts
    )
    async with rt.factory() as uow:
        source_receipt_id = await source_receipts.issue_in_uow(
            uow, proposal_context, origin="admin"
        )
        await uow.commit()
    proposals._provenance.attach_local(
        validated.draft,
        proposal_context,
        source_receipt_id=source_receipt_id,
        origin="admin",
    )
    commitment = Commitment(
        algorithm="HMAC-SHA-256",
        key_id="overview-writer-intent-v1",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )
    mapped = MappedOwnerMutation(
        draft=validated.draft,
        context=proposal_context,
        resource_scope=validated.resource_scope,
        intent_commitment=commitment,
        display_text="Create overview chronology timer",
    )
    coordinator = MutationCoordinator(
        proposals=_AdvancingProposals(proposals, rt.clock),
        prepared_display=PreparedMutationDisplayCipher(
            bytes(range(32)),
            source_key_id="overview-writer-display-v1",
            household_id=rt.household,
        ),
        mapper=_ChronologyMapper(mapped),
        authority=rt.service,
        clock=rt.clock,
        ids=_Ids(),
        uow_factory=AtomicMutationScope(rt.factory),
        actions=object(),
    )
    await coordinator.prepare(rt.context, object(), idempotency_key)
    with rt.engine.connect() as connection:
        row = connection.exec_driver_sql(
            "SELECT pm.created_at,pm.expires_at,p.created_at,p.expires_at "
            "FROM prepared_mutations pm JOIN action_proposals p ON p.id=pm.proposal_id"
        ).one()
    # Parse through production storage helpers without assuming equal writer samples.
    prepared_created = parse_utc_storage(row[0])
    prepared_expires = parse_utc_storage(row[1])
    proposal_created = parse_utc_storage(row[2])
    proposal_expires = parse_utc_storage(row[3])
    assert prepared_created < proposal_created
    assert prepared_expires < proposal_expires
    async with rt.factory() as uow:
        live = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        await uow.rollback()
    assert overview_snapshot_from_data(live).pending_operation_count == 1
    rt.clock.advance(prepared_expires - rt.clock.now())
    async with rt.factory() as uow:
        elapsed = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        await uow.rollback()
    assert overview_snapshot_from_data(elapsed).pending_operation_count == 0


async def test_corrupt_subject_metadata_fails_closed_and_restores_constraints(
    metadata_runtime,
) -> None:
    rt = metadata_runtime
    with rt.engine.connect() as connection:
        connection.exec_driver_sql("PRAGMA ignore_check_constraints=ON")
        try:
            connection.exec_driver_sql("UPDATE subjects SET active=2 WHERE id=?", (str(rt.owner),))
            with pytest.raises(ValueError, match="integer_invalid"):
                select_owner_overview(connection, rt.household, rt.clock.now())
            connection.rollback()
        finally:
            connection.exec_driver_sql("PRAGMA ignore_check_constraints=OFF")


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("id", "00000000-0000-4000-8000-00000000ABCD"),
        ("profile_class", "guest"),
        ("active", "1"),
        ("created_at", "not-a-time"),
        ("updated_at", "9999-01-01T00:00:00.000000Z"),
        ("revoked_at", support.auth._NOW.strftime("%Y-%m-%dT%H:%M:%S.000000Z")),
    ],
)
async def test_subject_projection_rejects_malformed_metadata(
    metadata_runtime, field: str, value: object
) -> None:
    rt = metadata_runtime
    with rt.engine.connect() as connection:
        row = dict(
            connection.exec_driver_sql(
                "SELECT id,household_id,profile_class,active,revoked_at,created_at,updated_at "
                "FROM subjects WHERE id=?",
                (str(rt.owner),),
            )
            .mappings()
            .one()
        )
    row[field] = value
    with pytest.raises(ValueError):
        snapshots._subject(row, rt.household, rt.clock.now())


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("p_id", None),
        ("s_id", None),
        ("p_origin", "local"),
        ("p_session_id", str(uuid4())),
        ("p_admin_session_id", str(uuid4())),
        ("p_idempotency_key", str(uuid4())),
        ("p_subject_id", str(uuid4())),
        ("p_household_id", str(uuid4())),
        ("pm_state", "unknown"),
        ("pm_expires_at", "not-a-time"),
    ],
)
async def test_operation_projection_rejects_broken_bindings_and_state(
    metadata_runtime, field: str, value: object
) -> None:
    rt = metadata_runtime
    rt.factory.register_repository_facades(action_repository_facades())
    async with rt.factory() as uow:
        await _prepared_pair(rt, uow, 1)
        await uow.commit()
    with rt.engine.connect() as connection:
        row = dict(
            connection.exec_driver_sql(
                snapshots._OPERATION_QUERY, (str(rt.household), str(rt.household))
            )
            .mappings()
            .one()
        )
    row[field] = value
    with pytest.raises(ValueError):
        snapshots._operation_expiry(row, rt.household, rt.clock.now())


async def test_snapshot_data_reconstruction_is_strict() -> None:
    subject_id = uuid4()
    expected = OverviewSnapshot((OverviewSubject(subject_id, ProfileClass.OWNER, True),), 0, None)
    assert overview_snapshot_from_data((((subject_id, "owner", True),), 0, None)) == expected
    with pytest.raises(ValueError, match="snapshot_data_invalid"):
        overview_snapshot_from_data((((subject_id, "guest", True),), 0, None))
    with pytest.raises(ValueError, match="snapshot_data_invalid"):
        overview_snapshot_from_data((((subject_id, "owner", True),), 129, None))
