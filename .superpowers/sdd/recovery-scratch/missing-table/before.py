"""Connected regressions for final-review approval producer/replay boundaries."""

from __future__ import annotations

import asyncio
from dataclasses import replace
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_core.domain.profile import CancelEnrollment, Modality, RequestEnrollment

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.integration.actions.test_owner_approval_identity_history import (
    _coordinator,
    _decision,
    _events,
    _face_consent,
    _prepare,
    _rollback_state,
)
from tests.integration.identity.test_enrollment_sql import (
    _enrollment_request,
    _owner_passkey_auth,
)
from tests.integration.storage.conftest import migrated_database as migrated_database
from tests.integration.storage.test_owner_approval_evidence_producers import _signer
from tests.integration.storage.test_owner_approval_views import (
    _accepted_owner_memory_harness,
)
from tests.integration.storage.test_owner_consent_views import _receipt
from tests.integration.storage.test_owner_memory_mutations import _owner_memory_runtime

pytest_plugins = ("tests.owner_lockout_support",)


def _request_command(prepared):
    draft = prepared.proposal.draft
    return RequestEnrollment(
        subject_id=draft.subject_id,
        modality=Modality(draft.modality),
        expected_profile_version=draft.expected_profile_version,
        expected_consent_receipt_id=draft.expected_consent_receipt_id,
        action_binding=prepared.binding,
        reenrollment_days=draft.reenrollment_days,
    )


@pytest.mark.asyncio
async def test_direct_enrollment_cannot_leave_a_real_staged_approval_pending(migrated_database):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        intent, key, prepared, grant = await _prepare(h, coordinator)
        command = _request_command(prepared)
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.connect() as tx:
            before = _rollback_state(tx, proposal_id, grant, h.child_id)
        try:
            session = await h.identity.identity_services.enrollment_mutations.request(
                command, grant
            )
        except PermissionError:
            # Rejecting the alternate entry must not spend the grant or mutate
            # enrollment/history; the real prepared-action path must still work.
            with h.database.engine.connect() as tx:
                assert _rollback_state(tx, proposal_id, grant, h.child_id) == before
            receipt = await coordinator.execute(h.context, intent, key, grant)
            with h.database.engine.connect() as tx:
                decision = _decision(tx, proposal_id)
                assert decision.receipt_id == receipt.receipt_id
        else:
            # A successful alternative must supply the same authentic decision
            # and durable action result, not silently leave the request pending.
            with h.database.engine.connect() as tx:
                assert _events(tx, proposal_id), "enrollment committed without approval evidence"
                decision = _decision(tx, proposal_id)
                assert decision.enrollment_id == session.id
                assert (
                    tx.exec_driver_sql(
                        "SELECT status FROM action_proposals WHERE id=?", (str(proposal_id),)
                    ).scalar_one()
                    == "executed"
                )
        assert decision.grant_id == grant
        assert decision.decision_action_id == proposal_id


@pytest.mark.asyncio
async def test_direct_cancellation_cannot_bypass_a_real_staged_approval(migrated_database):
    async with _owner_memory_runtime(migrated_database) as h:
        consent = _face_consent(h)
        create = _coordinator(h, consent=consent)
        create_intent, create_key, create_prepared, create_grant = await _prepare(h, create)
        await create.execute(h.context, create_intent, create_key, create_grant)
        with h.database.engine.connect() as tx:
            enrollment_id = _decision(tx, create_prepared.binding.proposal_id).enrollment_id
        assert enrollment_id is not None

        coordinator = _coordinator(h, enrollment_id=enrollment_id, consent=consent)
        intent, key, prepared, grant = await _prepare(h, coordinator, enrollment_id=enrollment_id)
        command = CancelEnrollment(
            subject_id=prepared.proposal.draft.subject_id,
            enrollment_id=enrollment_id,
            action_binding=prepared.binding,
        )
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.connect() as tx:
            before = _rollback_state(tx, proposal_id, grant, h.child_id)
        with pytest.raises(PermissionError):
            await h.identity.identity_services.enrollment_mutations.cancel(command, grant)
        with h.database.engine.connect() as tx:
            assert _rollback_state(tx, proposal_id, grant, h.child_id) == before

        receipt = await coordinator.execute(h.context, intent, key, grant)
        with h.database.engine.connect() as tx:
            decision = _decision(tx, proposal_id)
            assert decision.receipt_id == receipt.receipt_id
            assert decision.grant_id == grant
            assert decision.enrollment_id is None
            assert (
                tx.exec_driver_sql(
                    "SELECT state FROM enrollment_sessions WHERE id=?", (str(enrollment_id),)
                ).scalar_one()
                == "cancelled"
            )


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "lockout_case",
    ["guest_identity_services_only_inputs"],
    indirect=True,
)
@pytest.mark.parametrize("scope_kind", ("active", "owned"))
async def test_public_enrollment_request_rejects_real_consumed_context_for_staged_action(
    lockout_case, monkeypatch, scope_kind
):
    case = lockout_case

    # Phase 1: compose the already accepted real owner-memory graph in its own
    # canonical worker. No original crosses this phase boundary.
    h = await lockout_support._canonical_await(
        case.factory,
        _accepted_owner_memory_harness(case),
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    # Phase 2: retain the genuine signed FACE receipt helper. This selected
    # composition keeps `_receipt`'s internally canonical committed SQL phase
    # separate instead of wrapping it in another `_canonical_await`.
    consent = await _receipt(
        SimpleNamespace(
            factory=h.factory,
            household=h.context.principal.household_id,
            owner=h.context.principal.subject_id,
            keys=h.keys,
            clock=h.clock,
        ),
        h.child_id,
        child=True,
    )
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None

    # Phase 3: preserve real preparation, grant consumption, public request and
    # branch-specific transaction semantics in one canonical owner task.
    async def exercise() -> None:
        owner_task = asyncio.current_task()
        assert owner_task is not None
        coordinator = _coordinator(h, consent=consent)
        _, _, prepared, grant = await _prepare(h, coordinator)
        command = _request_command(prepared)
        proposal_id = prepared.binding.proposal_id
        scope = h.identity.identity_services.enrollment_mutations.mutation_scope
        service = h.identity.identity_services.enrollments
        ownership = service._action_ownership
        family = service._lockout_family
        actual_ownership = ownership.require_unstaged_in_uow
        calls = []

        async def observed_ownership(uow, binding):
            assert asyncio.current_task() is owner_task
            matching_originals = [
                (original, recorded_owner)
                for original, recorded_owner in case.custody["originals"]
                if original is uow
            ]
            assert matching_originals == [(uow, owner_task)]
            calls.append(("ownership", uow, binding.proposal_id))
            return await actual_ownership(uow, binding)

        async def forbidden_family(*args, **kwargs):
            calls.append(("family", args, kwargs))
            raise AssertionError("family qualification must be unreachable")

        async def reject_public_request(auth, consumed_uow):
            with monkeypatch.context() as local_patch:
                local_patch.setattr(
                    ownership,
                    "require_unstaged_in_uow",
                    observed_ownership,
                )
                local_patch.setattr(
                    family,
                    "require_lockout_recovery_qualified_in_uow",
                    forbidden_family,
                )
                with pytest.raises(PermissionError) as rejected:
                    await service.request(command, auth)
            assert rejected.value.args == ("staged_action_requires_action_coordinator",)
            assert len(calls) == 1
            assert calls[0][0] == "ownership"
            assert calls[0][2] == proposal_id
            if scope_kind == "active":
                assert calls[0][1] is consumed_uow
            else:
                assert calls[0][1] is not consumed_uow

        if scope_kind == "active":
            before = await lockout_support._canonical_sql(
                h.factory,
                lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
            )
            async with scope.open() as consumed_uow:
                try:
                    auth = await h.identity.identity_services.authentication.consume_in_uow(
                        consumed_uow,
                        grant,
                        prepared.binding,
                    )
                    await reject_public_request(auth, consumed_uow)
                finally:
                    await consumed_uow.rollback()
            consumed_outcome = consumed_uow.transaction_outcome
            assert consumed_outcome is not None
            assert consumed_outcome.state == "rolled_back"
            assert consumed_outcome.exit_complete
            assert consumed_uow.terminal_release_complete
        else:
            async with scope.open() as consumed_uow:
                auth = await h.identity.identity_services.authentication.consume_in_uow(
                    consumed_uow,
                    grant,
                    prepared.binding,
                )
                await consumed_uow.commit()
            consumed_outcome = consumed_uow.transaction_outcome
            assert consumed_outcome is not None
            assert consumed_outcome.state == "committed"
            assert consumed_outcome.exit_complete
            assert consumed_uow.terminal_release_complete
            before = await lockout_support._canonical_sql(
                h.factory,
                lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
            )
            await reject_public_request(auth, consumed_uow)
            request_uow = calls[0][1]
            request_outcome = request_uow.transaction_outcome
            assert request_outcome is not None
            assert request_outcome.state == "rolled_back"
            assert request_outcome.exit_complete
            assert request_uow.terminal_release_complete

        after = await lockout_support._canonical_sql(
            h.factory,
            lambda tx: _rollback_state(tx, proposal_id, grant, h.child_id),
        )
        assert after == before

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
    assert case.factory._active_owner is None


@pytest.mark.asyncio
async def test_direct_enrollment_fails_closed_when_modern_action_table_is_missing(
    migrated_database,
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        _, _, prepared, grant = await _prepare(h, coordinator)
        command = _request_command(prepared)
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.connect() as tx:
            before = _rollback_state(tx, proposal_id, grant, h.child_id)
        with h.database.engine.begin() as tx:
            tx.exec_driver_sql("ALTER TABLE action_proposals RENAME TO damaged_action_proposals")
        try:
            with pytest.raises(PermissionError):
                await h.identity.identity_services.enrollment_mutations.request(command, grant)
        finally:
            with h.database.engine.begin() as tx:
                tx.exec_driver_sql(
                    "ALTER TABLE damaged_action_proposals RENAME TO action_proposals"
                )
        with h.database.engine.connect() as tx:
            assert _rollback_state(tx, proposal_id, grant, h.child_id) == before


@pytest.mark.asyncio
async def test_public_enrollment_preserves_real_sql_unstaged_row_absence(migrated_database):
    async with _owner_memory_runtime(migrated_database) as h:
        consent = _face_consent(h)
        command = _enrollment_request(
            h.keys,
            h.context.principal.household_id,
            h.context.principal.subject_id,
            h.child_id,
            consent.id,
        )
        proposal_id = command.action_binding.proposal_id
        with h.database.engine.connect() as tx:
            assert (
                tx.exec_driver_sql(
                    "SELECT 1 FROM action_proposals WHERE id=?", (str(proposal_id),)
                ).first()
                is None
            )

        session = await h.identity.identity_services.enrollments.request(
            command,
            _owner_passkey_auth(
                h.context.principal.subject_id,
                command.action_binding,
                h.clock.now(),
            ),
        )

        assert session.subject_id == h.child_id
        assert session.state == "requested"
        with h.database.engine.connect() as tx:
            assert (
                tx.exec_driver_sql(
                    "SELECT 1 FROM action_proposals WHERE id=?", (str(proposal_id),)
                ).first()
                is None
            )


@pytest.mark.asyncio
@pytest.mark.parametrize("damage", ("missing", "bad"))
async def test_real_prepared_replay_rejects_missing_or_bad_original_decision(
    migrated_database, damage
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        intent, key, prepared, grant = await _prepare(h, coordinator)
        receipt = await coordinator.execute(h.context, intent, key, grant)
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.connect() as tx:
            before_replay = _events(tx, proposal_id)
        assert await coordinator.execute(h.context, intent, key, grant) == receipt
        with h.database.engine.connect() as tx:
            assert _events(tx, proposal_id) == before_replay
        with h.database.engine.begin() as tx:
            original = _events(tx, proposal_id)
            assert len(original) == 1 and original[0][0] == "decision"
            tx.exec_driver_sql(
                "DELETE FROM action_approval_event_evidence WHERE request_id=?",
                (str(proposal_id),),
            )
            if damage == "bad":
                kind, payload, key_id, _ = original[0]
                tx.exec_driver_sql(
                    "INSERT INTO action_approval_event_evidence "
                    "(request_id,request_version,record_kind,payload,key_id,mac) "
                    "VALUES (?,1,?,?,?,?)",
                    (str(proposal_id), kind, payload, key_id, "A" * 43 + "="),
                )
            damaged = _rollback_state(tx, proposal_id, grant, h.child_id)
        with pytest.raises((ValueError, PermissionError)):
            await coordinator.execute(h.context, intent, key, grant)
        with h.database.engine.connect() as tx:
            assert _rollback_state(tx, proposal_id, grant, h.child_id) == damaged


@pytest.mark.asyncio
async def test_real_prepared_replay_rejects_validly_signed_wrong_original_grant(
    migrated_database,
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        intent, key, prepared, grant = await _prepare(h, coordinator)
        await coordinator.execute(h.context, intent, key, grant)
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.begin() as tx:
            decision = _decision(tx, proposal_id)
            wrong = replace(decision, grant_id=uuid4())
            sealed = _signer().seal_decision(wrong)
            deleted = tx.exec_driver_sql(
                "DELETE FROM action_approval_event_evidence WHERE request_id=?",
                (str(proposal_id),),
            ).rowcount
            inserted = tx.exec_driver_sql(
                "INSERT INTO action_approval_event_evidence "
                "(request_id,request_version,record_kind,payload,key_id,mac) "
                "VALUES (?,1,'decision',?,?,?)",
                (
                    str(proposal_id),
                    sealed.payload,
                    sealed.commitment.key_id,
                    sealed.commitment.value_b64,
                ),
            ).rowcount
            assert deleted == inserted == 1
            damaged = _rollback_state(tx, proposal_id, grant, h.child_id)
        with pytest.raises(PermissionError):
            await coordinator.execute(h.context, intent, key, grant)
        with h.database.engine.connect() as tx:
            assert _rollback_state(tx, proposal_id, grant, h.child_id) == damaged


@pytest.mark.asyncio
async def test_real_prepared_replay_preserves_authenticated_marker_zero_legacy(
    migrated_database,
):
    async with _owner_memory_runtime(migrated_database) as h:
        coordinator = _coordinator(h)
        intent, key, prepared, grant = await _prepare(h, coordinator)
        proposal_id = prepared.binding.proposal_id
        with h.database.engine.begin() as tx:
            deleted = tx.exec_driver_sql(
                "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                (str(proposal_id),),
            ).rowcount
            changed = tx.exec_driver_sql(
                "UPDATE action_proposals SET approval_evidence_format=0 WHERE id=?",
                (str(proposal_id),),
            ).rowcount
        assert deleted == changed == 1

        receipt = await coordinator.execute(h.context, intent, key, grant)
        with h.database.engine.connect() as tx:
            before_replay = _rollback_state(tx, proposal_id, grant, h.child_id)
            assert (
                tx.exec_driver_sql(
                    "SELECT count(*) FROM action_approval_request_evidence WHERE request_id=?",
                    (str(proposal_id),),
                ).scalar_one()
                == 0
            )
            assert _events(tx, proposal_id) == ()

        assert await coordinator.execute(h.context, intent, key, grant) == receipt

        with h.database.engine.connect() as tx:
            assert _rollback_state(tx, proposal_id, grant, h.child_id) == before_replay
            assert (
                tx.exec_driver_sql(
                    "SELECT count(*) FROM action_approval_request_evidence WHERE request_id=?",
                    (str(proposal_id),),
                ).scalar_one()
                == 0
            )
            assert _events(tx, proposal_id) == ()

