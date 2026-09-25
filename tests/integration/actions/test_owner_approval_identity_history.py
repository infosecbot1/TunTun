"""Private SQLCipher enrollment history, rollback and exact signed-ID selection.

The mapper is a test-only identity intent adapter, not an installed HTTP route.
Preparation, owner authority, P256 assertion, grant consumption, action execution,
enrollment UUID generation, signing and history selection remain actual code.
No installed HTTP enrollment intent or biometric capture readiness is implied.
"""

from __future__ import annotations

from datetime import timedelta
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import IdentityActionDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import ProposalContext
from tuntun_core.adapters.sqlcipher.identity_repositories import SqlEnrollmentRepository
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
    approval_history_snapshot_from_data,
    approval_history_support_selection,
    verify_approval_history,
)
from tuntun_core.adapters.sqlcipher.owner_approval_snapshots import (
    load_approval_evidence_data,
    load_approval_support_data,
)
from tuntun_core.adapters.sqlcipher.prepared_display_crypto import PreparedMutationDisplayCipher
from tuntun_core.api.mutations import MappedOwnerMutation, MutationCoordinator
from tuntun_core.bootstrap.action_memory import UuidFactory
from tuntun_core.domain.profile import ConsentPurpose, EnrollmentSession
from tuntun_core.services.actions.approval_evidence import CommitmentValue, SealedApprovalEvidence
from tuntun_core.services.actions.parameter_binding import (
    ActionResourceScopeBuilder,
    enrollment_cancel_parameters,
    enrollment_request_parameters,
)
from tuntun_core.services.storage_time import parse_utc_storage
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

from tests.integration.storage.conftest import migrated_database as migrated_database
from tests.integration.storage.test_owner_approval_evidence_producers import _signer
from tests.integration.storage.test_owner_consent_views import _receipt
from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime, _verify


class _IdentityMapper:
    """Only adapts an explicit test intent; never authorizes or fabricates results."""

    def __init__(self, harness, consent, *, enrollment_id: UUID | None = None):
        self.h = harness
        self.consent = consent
        self.enrollment_id = enrollment_id

    @property
    def intent(self):
        return (
            "request-child-face-enrollment"
            if self.enrollment_id is None
            else "cancel-child-face-enrollment"
        )

    def intent_commitment(self, context, idempotency_key, intent):
        assert intent == self.intent
        return self.h.actions.action_parameter_commitments.commit_private(
            "test.owner.identity.intent.v1",
            canonical_mapping_bytes(
                {
                    "subject": self.h.child_id,
                    "consent": self.consent.id,
                    "enrollment": self.enrollment_id,
                    "session": context.principal.admin_session_id,
                    "idempotency_key": idempotency_key,
                }
            ),
        )

    async def map_in_uow(self, uow, context, intent, idempotency_key):
        h = self.h
        assert await h.owner.auth.sessions.require_current_in_uow(uow, context, h.clock.now()) == (
            context
        )
        profile = await uow.profiles.get_scoped(context.principal.household_id, h.child_id)
        consent = await h.identity.identity_services.consents.require_current_in_uow(
            uow, h.child_id, ConsentPurpose.FACE, h.clock.now()
        )
        assert consent == self.consent and profile.active
        common = dict(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="identity",
            subject_id=profile.id,
            uncertainty_micros=0,
            expires_at=min(
                h.clock.now() + timedelta(minutes=5),
                context.principal.idle_expires_at,
                context.principal.absolute_expires_at,
            ),
            idempotency_key=idempotency_key,
        )
        if self.enrollment_id is None:
            parameters = SimpleNamespace(
                subject_id=profile.id,
                modality="face",
                expected_profile_version=profile.version,
                expected_consent_receipt_id=consent.id,
                reenrollment_days=180,
            )
            draft = IdentityActionDraft(
                **common,
                action_name="identity.enroll",
                resource_id=profile.id,
                modality="face",
                expected_profile_version=profile.version,
                expected_consent_receipt_id=consent.id,
                reenrollment_days=180,
                parameters_commitment=h.actions.action_parameter_commitments.commit_private(
                    "action.parameters",
                    canonical_mapping_bytes(enrollment_request_parameters(parameters)),
                ),
            )
            display_text = "Request child face enrollment"
        else:
            parameters = SimpleNamespace(
                subject_id=profile.id,
                enrollment_id=self.enrollment_id,
            )
            draft = IdentityActionDraft(
                **common,
                action_name="identity.enrollment.cancel",
                resource_id=self.enrollment_id,
                modality=None,
                enrollment_id=self.enrollment_id,
                parameters_commitment=h.actions.action_parameter_commitments.commit_private(
                    "action.parameters",
                    canonical_mapping_bytes(enrollment_cancel_parameters(parameters)),
                ),
            )
            display_text = "Cancel child face enrollment"
        proposal_context = ProposalContext(
            household_id=context.principal.household_id,
            subject_id=context.principal.subject_id,
            actor_subject_id=context.principal.subject_id,
            session_id=context.principal.admin_session_id,
            turn_id=uuid4(),
        )
        source = await h.actions.local_action_sources.issue_in_uow(
            uow, proposal_context, origin="admin"
        )
        h.actions.action_provenance.attach_local(
            draft, proposal_context, source_receipt_id=source, origin="admin"
        )
        return MappedOwnerMutation(
            draft=draft,
            context=proposal_context,
            resource_scope=ActionResourceScopeBuilder().build(draft),
            intent_commitment=self.intent_commitment(context, idempotency_key, intent),
            display_text=display_text,
        )

    async def review_in_uow(self, uow, context, intent, proposal):
        assert intent == self.intent
        assert proposal.draft.subject_id == self.h.child_id
        return None


def _face_consent(h):
    # Seed a genuinely signed current consent, not a successful auth mock.
    return _receipt(
        SimpleNamespace(
            engine=h.database.engine,
            household=h.context.principal.household_id,
            owner=h.context.principal.subject_id,
            keys=h.keys,
            clock=h.clock,
        ),
        h.child_id,
        child=True,
    )


def _coordinator(h, *, enrollment_id: UUID | None = None, consent=None):
    consent = _face_consent(h) if consent is None else consent
    return MutationCoordinator(
        proposals=h.actions.action_proposals,
        prepared_display=PreparedMutationDisplayCipher(
            h.keys.profile.root_key,
            source_key_id=h.keys.profile.key_id,
            household_id=h.context.principal.household_id,
        ),
        mapper=_IdentityMapper(h, consent, enrollment_id=enrollment_id),
        authority=h.owner.auth.sessions,
        clock=h.clock,
        ids=UuidFactory(),
        uow_factory=AtomicMutationScope(h.factory),
        actions=h.actions.action_mutations,
    )


async def _prepare(h, coordinator, *, enrollment_id: UUID | None = None):
    intent = (
        "request-child-face-enrollment" if enrollment_id is None else "cancel-child-face-enrollment"
    )
    key = uuid4()
    prepared = await coordinator.prepare(h.context, intent, key)
    assert prepared.proposal.draft.enrollment_id == enrollment_id
    assert prepared.proposal.required_assurance == "passkey_verified"
    grant = await _verify(h, prepared, key)
    return intent, key, prepared, grant.step_up_grant_id


def _events(tx, proposal_id):
    return tuple(
        tuple(row)
        for row in tx.exec_driver_sql(
            "SELECT record_kind,payload,key_id,mac FROM action_approval_event_evidence "
            "WHERE request_id=? ORDER BY record_kind",
            (str(proposal_id),),
        ).fetchall()
    )


def _decision(tx, proposal_id):
    (row,) = _events(tx, proposal_id)
    kind, payload, key_id, mac = row
    assert kind == "decision"
    return _signer().open_decision(
        SealedApprovalEvidence(payload, CommitmentValue("HMAC-SHA-256", key_id, mac))
    )


def _enrollments(tx, child_id):
    return tuple(
        tuple(row)
        for row in tx.exec_driver_sql(
            "SELECT id,subject_id,auth_receipt_id,consent_receipt_id,state FROM "
            "enrollment_sessions WHERE subject_id=? ORDER BY id",
            (str(child_id),),
        ).fetchall()
    )


def _observe_generated(monkeypatch):
    original = SqlEnrollmentRepository.create
    generated = []

    async def observed(self, command, auth, **kwargs):
        result = await original(self, command, auth, **kwargs)
        assert type(result) is EnrollmentSession
        generated.append((result, auth.grant_id))
        return result

    monkeypatch.setattr(SqlEnrollmentRepository, "create", observed)
    return generated


@pytest.mark.asyncio
async def test_enrollment_event_carries_real_generated_id_and_consumed_passkey(
    migrated_database, monkeypatch
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        intent, key, prepared, grant = await _prepare(h, coordinator)
        generated = _observe_generated(monkeypatch)
        with h.database.engine.connect() as tx:
            assert _enrollments(tx, h.child_id) == ()
            assert _events(tx, prepared.binding.proposal_id) == ()
            assert (
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
                ).scalar_one()
                is None
            )
        receipt = await coordinator.execute(h.context, intent, key, grant)
        assert receipt.outcome == "executed"
        assert len(generated) == 1
        session, original_grant = generated[0]
        assert original_grant == grant and session.subject_id == h.child_id
        with h.database.engine.connect() as tx:
            decision = _decision(tx, prepared.binding.proposal_id)
            (row,) = _enrollments(tx, h.child_id)
            assert UUID(row[0]) == session.id == decision.enrollment_id
            assert row[2] == str(grant) and row[4] == "requested"
            assert decision.grant_id == grant and decision.claim_id is None
            assert decision.receipt_id == receipt.receipt_id
            assert decision.decision_action_id == prepared.binding.proposal_id
            assert decision.actor_subject_id == h.context.principal.subject_id
            assert decision.cause == "accepted_action" and decision.decision == "approved"
            consumed = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant),)
            ).scalar_one()
            assert decision.reviewed_at == decision.grant_consumed_at == parse_utc_storage(consumed)


def _rollback_state(tx, proposal_id, grant_id, child_id):
    return (
        _enrollments(tx, child_id),
        _events(tx, proposal_id),
        tuple(
            tx.exec_driver_sql(
                "SELECT status,execution_receipt_id FROM action_proposals WHERE id=?",
                (str(proposal_id),),
            ).one()
        ),
        tx.exec_driver_sql(
            "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(grant_id),)
        ).scalar_one(),
        tx.exec_driver_sql(
            "SELECT count(*) FROM action_receipts WHERE proposal_id=?", (str(proposal_id),)
        ).scalar_one(),
        tuple(tuple(row) for row in tx.exec_driver_sql("SELECT * FROM audit_receipts ORDER BY id")),
    )


@pytest.mark.asyncio
async def test_failing_event_insert_rolls_back_real_enrollment_and_all_action_effects(
    migrated_database, monkeypatch
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        _, _, prepared, grant = await _prepare(h, coordinator)
        proposal_id = prepared.binding.proposal_id
        generated = _observe_generated(monkeypatch)
        with h.database.engine.connect() as tx:
            before = _rollback_state(tx, proposal_id, grant, h.child_id)
        async with AtomicMutationScope(h.factory).open() as uow:
            try:
                await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "CREATE TEMP TRIGGER identity_history_fail BEFORE INSERT ON "
                            "action_approval_event_evidence BEGIN SELECT "
                            "RAISE(ABORT,'identity-history-event-fault'); END"
                        ).rowcount
                    )
                )
                with pytest.raises(IntegrityError, match="identity-history-event-fault"):
                    await h.actions.action_mutations.execute_in_uow(uow, proposal_id, grant)
                assert len(generated) == 1
                inside = await uow.run_sync(
                    lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id)
                )
                assert inside[0][0][0] == str(generated[0][0].id)
                assert inside[1] == () and inside[2][0] == "executed"
                assert inside[3] is not None and inside[4] == 1
                assert inside[5] != before[5]  # actual requested audit already appended
            finally:
                await uow.rollback()
        with h.database.engine.connect() as tx:
            assert _rollback_state(tx, proposal_id, grant, h.child_id) == before
        async with h.factory() as uow:
            try:
                assert (
                    await uow.run_sync(
                        lambda tx: tx.exec_driver_sql(
                            "SELECT count(*) FROM sqlite_temp_master "
                            "WHERE type='trigger' AND name='identity_history_fail'"
                        ).scalar_one()
                    )
                    == 0
                )
            finally:
                await uow.rollback()


async def _history_in_uow(h, uow):
    keys = ApprovalHistoryVerificationKeys(request_decision_material=h.keys.action_parameters)
    observed_at = h.clock.now()
    statements = []

    def trace(connection, cursor, statement, parameters, context, executemany):
        statements.append(statement.lower())

    event.listen(h.database.engine, "before_cursor_execute", trace)
    try:
        first = await uow.run_sync(
            lambda tx: load_approval_evidence_data(
                tx, h.context.principal.household_id, observed_at
            )
        )
        selection = approval_history_support_selection(
            approval_history_snapshot_from_data(first), keys=keys
        )
        supports = await uow.run_sync(lambda tx: load_approval_support_data(tx, selection))
        assert statements and all(sql.lstrip().startswith("select") for sql in statements)
        assert all(
            forbidden not in sql
            for sql in statements
            for forbidden in ("select *", "draft_ciphertext", "display_ciphertext", "wrapped_dek")
        )
    finally:
        event.remove(h.database.engine, "before_cursor_execute", trace)
    snapshot = approval_history_snapshot_from_data((first[0], first[1], first[2] + supports))
    return snapshot, supports, keys, selection


@pytest.mark.asyncio
async def test_detached_original_enrollment_is_selected_by_signed_id_and_not_replaced(
    migrated_database,
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        accepted = []
        for _ in range(2):
            intent, key, prepared, grant = await _prepare(h, coordinator)
            await coordinator.execute(h.context, intent, key, grant)
            with h.database.engine.connect() as tx:
                accepted.append((_decision(tx, prepared.binding.proposal_id), prepared))
        first, first_prepared = accepted[0]
        second, _ = accepted[1]
        assert first.enrollment_id != second.enrollment_id
        _, _, unexecuted, third_grant = await _prepare(h, coordinator)
        assert len({first.grant_id, second.grant_id, third_grant}) == 3
        with h.database.engine.connect() as tx:
            before = _enrollments(tx, h.child_id)
            events_before = _events(tx, first_prepared.binding.proposal_id)
            assert _events(tx, unexecuted.binding.proposal_id) == ()
            assert (
                tx.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?", (str(third_grant),)
                ).scalar_one()
                is None
            )
        async with h.factory() as uow:
            try:
                snapshot, _, keys, selection = await _history_in_uow(h, uow)
                assert first.enrollment_id in selection[7]
                assert third_grant not in selection[8]
                verify_approval_history(snapshot, keys=keys)  # qualify fixture BEFORE corruption
                changed = await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE enrollment_sessions SET auth_receipt_id=? WHERE id=?",
                            (str(third_grant), str(first.enrollment_id)),
                        ).rowcount
                    )
                )
                assert changed == 1
                snapshot, supports, keys, selection = await _history_in_uow(h, uow)
                assert first.enrollment_id in selection[7]
                assert third_grant not in selection[8]
                selected = {
                    dict(fields)["id"]: dict(fields)
                    for name, fields in supports
                    if name == "enrollment"
                }
                assert first.enrollment_id in selected and second.enrollment_id in selected
                assert selected[first.enrollment_id]["auth_receipt_id"] == third_grant
                assert selected[first.enrollment_id]["subject_id"] == h.child_id
                with pytest.raises((ValueError, PermissionError)):
                    verify_approval_history(snapshot, keys=keys)
                assert (
                    await uow.run_sync(lambda tx: _events(tx, first_prepared.binding.proposal_id))
                    == events_before
                )
            finally:
                await uow.rollback()
        with h.database.engine.connect() as tx:
            assert _enrollments(tx, h.child_id) == before
            assert _events(tx, first_prepared.binding.proposal_id) == events_before
