"""Connected storage specifications for the owner approval list reader.

The production module is intentionally imported only by ``_reader``.  This keeps
the signed HTTP empty-source test as the first connected RED while Task 6 source is
absent, rather than turning collection into an import-error substitute.
"""

from __future__ import annotations

import asyncio
import importlib
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import event
from tuntun_contracts.actions import IdentityActionDraft, MemoryActionDraft
from tuntun_core.adapters.sqlcipher.approval_action_history import SqlActionApprovalClosureWriter
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
)
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import OwnerApprovalTokenCipher
from tuntun_core.api.memory_action_mapper import MemoryApproveIntent, MemoryRejectIntent
from tuntun_core.api.owner_admin_dtos import ApprovalFilter
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import ApprovalRequestKey
from tuntun_core.services.identity.consent import ConsentService
from tuntun_core.services.storage_time import parse_utc_storage

from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage import test_owner_approval_evidence_producers as evidence
from tests.integration.storage.test_owner_memory_mutations import (
    _owner_memory_runtime,
    _prepare,
    _verify,
)

pytestmark = pytest.mark.asyncio


def _history_keys(harness: Any) -> ApprovalHistoryVerificationKeys:
    return ApprovalHistoryVerificationKeys(harness.keys.action_parameters)


def _reader(harness: Any) -> Any:
    # Deferred until the Task 6 production path is released.
    from tuntun_core.adapters.sqlcipher.owner_approval_views import (  # noqa: PLC0415
        SqlOwnerApprovalReader,
    )

    return SqlOwnerApprovalReader(
        household_id=harness.context.principal.household_id,
        async_uow_factory=harness.factory,
        clock=harness.clock,
        keys=harness.keys,
        authority=harness.owner.auth.sessions,
        consents=harness.identity.identity_services.consents,
        history_keys=_history_keys(harness),
    )


def _cipher(harness: Any) -> OwnerApprovalTokenCipher:
    material = harness.keys.action_parameters
    return OwnerApprovalTokenCipher(
        material.root_key,
        source_key_id=material.key_id,
        household_id=harness.context.principal.household_id,
    )


def _producer(harness: Any) -> Any:
    principal = harness.context.principal
    return SimpleNamespace(
        engine=harness.database.engine,
        factory=harness.factory,
        identity=harness.identity,
        runtime=harness.actions,
        clock=harness.clock,
        household=principal.household_id,
        actor=principal.subject_id,
        session=principal.admin_session_id,
    )


async def _stage_action(harness: Any, kind: str) -> Any:
    producer = _producer(harness)
    context = evidence._context_for(producer, actorless=kind == "sensitive_change")
    if kind in {"memory.delete", "memory.export"}:
        target = uuid4()
        draft = MemoryActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="memory",
            resource_id=target,
            parameters_commitment=evidence._commitment(),
            uncertainty_micros=0,
            expires_at=harness.clock.now() + timedelta(minutes=5),
            idempotency_key=uuid4(),
            action_name=kind,
            subject_id=harness.context.principal.subject_id,
            memory_id=target,
            expected_version=1,
            export_format="json" if kind == "memory.export" else None,
        )
    else:
        draft = evidence._action(producer, kind)
    await evidence._attach(producer, draft, context)
    await producer.runtime.action_proposals.stage(draft, context)
    return draft


async def _decide_child(harness: Any, *, reject: bool = False) -> Any:
    intent, key, prepared = await _prepare(
        harness,
        intent_type=MemoryRejectIntent if reject else MemoryApproveIntent,
    )
    grant = await _verify(harness, prepared, key)
    receipt = await harness.owner.mutations.execute(
        harness.context,
        intent,
        key,
        grant.step_up_grant_id,
    )
    return grant, receipt


async def test_real_pending_child_hint_is_body_free_and_new_handle_resolves(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        statements: list[str] = []

        def before_cursor_execute(
            _conn: Any,
            _cursor: Any,
            statement: str,
            _parameters: Any,
            _context: Any,
            _executemany: bool,
        ) -> None:
            statements.append(statement.lower())

        event.listen(h.database.engine, "before_cursor_execute", before_cursor_execute)
        try:
            view = await _reader(h).approvals(h.context, ApprovalFilter())
        finally:
            event.remove(h.database.engine, "before_cursor_execute", before_cursor_execute)

        assert len(view.items) == 1
        item = view.items[0]
        assert item.kind == "memory"
        assert item.state == "pending"
        assert item.summary == "approval.memory.guardian_review"
        assert item.consent_health == "ok"
        assert item.requires_step_up is True
        assert item.approval_id.startswith("appr_r1_")
        assert len(item.approval_id) == 114
        target = _cipher(h).open_request(h.context, item.approval_id, now=h.clock.now())
        assert target.key == ApprovalRequestKey("memory", h.proposal_id, 1)
        assert target.target_id == h.child_id and target.pending_at_issuance is True
        assert target.expires_at == min(
            h.clock.now() + timedelta(minutes=5),
            h.context.principal.idle_expires_at,
            h.context.principal.absolute_expires_at,
            item.expires_at,
        )
        # The GET preflight is metadata-only.  Mutation resolution remains the
        # whole-draft/authority boundary and must accept this still-current hint.
        async with h.factory() as uow:
            try:
                resolved = await h.owner.memory_approvals.resolve_in_uow(
                    uow, h.context, item.approval_id
                )
                assert resolved.proposal_id == h.proposal_id
            finally:
                await uow.rollback()
        sql = "\n".join(statements)
        assert "encrypted_content" not in sql
        assert "content_json" not in sql
        assert not any(word in sql for word in (" insert ", " update ", " delete ", " replace "))


async def test_actual_staging_projects_all_five_kinds_and_exact_filters_and_cursor(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        for kind in ("identity_enrollment", "budget", "provider", "sensitive_change"):
            await _stage_action(h, kind)

        reader = _reader(h)
        page = await reader.approvals(h.context, ApprovalFilter(limit=100))
        assert {item.kind for item in page.items} == {
            "memory",
            "identity_enrollment",
            "budget",
            "provider",
            "sensitive_change",
        }
        assert all(item.state == "pending" for item in page.items)
        assert [item.created_at for item in page.items] == sorted(
            item.created_at for item in page.items
        )
        assert len({item.approval_id for item in page.items}) == len(page.items)

        first = await reader.approvals(h.context, ApprovalFilter(limit=1))
        assert len(first.items) == 1 and first.next_cursor is not None
        seen = [first.items[0].approval_id]
        cursor = first.next_cursor
        while cursor is not None:
            current = await reader.approvals(h.context, ApprovalFilter(limit=1, cursor=cursor))
            seen.extend(item.approval_id for item in current.items)
            cursor = current.next_cursor
        assert len(seen) == len(set(seen)) == len(page.items)

        for kind in (
            "memory",
            "identity_enrollment",
            "budget",
            "provider",
            "sensitive_change",
        ):
            selected = await reader.approvals(h.context, ApprovalFilter(kind=kind, limit=100))
            assert selected.items and {item.kind for item in selected.items} == {kind}
        unavailable = await reader.approvals(
            h.context, ApprovalFilter(risk="unavailable", limit=100)
        )
        assert unavailable.items and all(item.risk == "unavailable" for item in unavailable.items)
        unfiltered = await reader.approvals(h.context, ApprovalFilter(limit=100))
        assert any(item.risk == "unavailable" for item in unfiltered.items)
        with pytest.raises(ValueError):
            await reader.approvals(
                h.context,
                ApprovalFilter(kind="provider", limit=1, cursor=first.next_cursor),
            )


async def test_identity_enrollment_create_and_cancellation_remain_distinct(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        producer = _producer(h)
        context = evidence._context_for(producer)
        create = IdentityActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            resource_type="identity",
            resource_id=h.child_id,
            parameters_commitment=evidence._commitment(),
            uncertainty_micros=0,
            expires_at=h.clock.now() + timedelta(minutes=5),
            idempotency_key=uuid4(),
            action_name="identity.enroll",
            subject_id=h.child_id,
            modality="face",
            expected_profile_version=1,
            expected_consent_receipt_id=h.consent.id,
            reenrollment_days=365,
        )
        await evidence._attach(producer, create, context)
        await h.actions.action_proposals.stage(create, context)
        await _stage_action(h, "identity_enrollment")

        page = await _reader(h).approvals(
            h.context, ApprovalFilter(kind="identity_enrollment", limit=100)
        )

        assert len(page.items) == 2
        assert {item.summary for item in page.items} == {
            "approval.identity.enroll",
            "approval.identity.cancel",
        }


@pytest.mark.parametrize("reject", (False, True))
async def test_actual_child_decision_uses_consumed_grant_and_is_immutable_after_closure(
    migrated_database: Any,
    reject: bool,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        grant, _receipt = await _decide_child(h, reject=reject)
        with h.database.engine.connect() as tx:
            consumed = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).scalar_one()
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (item,) = page.items
        assert item.state == ("rejected" if reject else "approved")
        assert item.reviewed_at is not None
        assert (
            item.reviewed_at.isoformat(timespec="microseconds").replace("+00:00", "Z") == consumed
        )
        assert item.requires_step_up is False
        assert item.expires_at is not None
        target = _cipher(h).open_request(h.context, item.approval_id, now=h.clock.now())
        assert target.pending_at_issuance is False
        assert target.expires_at == min(
            h.clock.now() + timedelta(minutes=5),
            h.context.principal.idle_expires_at,
            h.context.principal.absolute_expires_at,
        )

        # A later closure cannot rewrite an authenticated human decision.
        writer = ApprovalClosureHistory(
            evidence=ApprovalEvidenceRepository(commitments=evidence._signer()),
            commitments=evidence._signer(),
        )
        async with h.factory() as uow:
            try:
                await uow.run_sync(
                    lambda tx: writer.preserve_first_closure_in_tx(
                        tx,
                        namespace="memory",
                        request_id=h.proposal_id,
                        request_version=1,
                        household_id=h.context.principal.household_id,
                        cause="consent_revoked",
                        actor_subject_id=h.context.principal.subject_id,
                        closed_at=h.clock.now(),
                    )
                )
                await uow.commit()
            except BaseException:
                await uow.rollback()
                raise
        again = await _reader(h).approvals(h.context, ApprovalFilter())
        assert again.items[0].state == item.state
        assert again.items[0].reviewed_at == item.reviewed_at


async def test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        delete = await _stage_action(h, "memory.delete")
        export = await _stage_action(h, "memory.export")
        cancel = await _stage_action(h, "identity_enrollment")
        budget = await _stage_action(h, "budget")
        producer = _producer(h)
        closer = SqlActionApprovalClosureWriter(
            evidence=ApprovalEvidenceRepository(commitments=evidence._signer()),
            commitments=evidence._signer(),
        )
        async with h.factory() as uow:
            try:
                await uow.run_sync(
                    lambda tx: closer.close_pending_actor_requests_in_tx(
                        tx,
                        household_id=producer.household,
                        actor_subject_id=producer.actor,
                        through_generation=h.context.principal.owner_generation,
                        closed_at=h.clock.now(),
                    )
                )
                await uow.commit()
            except BaseException:
                await uow.rollback()
                raise
        later = h.clock.now() + timedelta(minutes=6)
        monkeypatch.setattr(h.clock, "now", lambda: later)
        page = await _reader(h).approvals(h.context, ApprovalFilter(limit=100))
        by_target = {
            _cipher(h)
            .open_request(h.context, item.approval_id, now=h.clock.now())
            .key.request_id: item
            for item in page.items
        }
        assert delete.proposal_id in by_target and export.proposal_id in by_target
        assert by_target[delete.proposal_id].kind == by_target[export.proposal_id].kind == "memory"
        assert cancel.proposal_id in by_target and budget.proposal_id in by_target
        assert {item.state for item in page.items} <= {"expired", "closed"}


async def test_inactive_history_stays_visible_but_corrupt_current_metadata_fails_page(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        with h.database.engine.begin() as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET active=0 WHERE id=?", (str(h.child_id),)
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "unavailable"
        assert historical.requires_step_up is False

        with h.database.engine.begin() as tx:
            tx.exec_driver_sql("UPDATE subjects SET active=1 WHERE id=?", (str(h.child_id),))
            tx.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities SET commitment_json='{}' "
                "WHERE proposal_id=?",
                (str(h.proposal_id),),
            )
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())


async def test_stale_issued_hint_is_denied_by_actual_resolver_after_status_change(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id
        await _decide_child(h)
        async with h.factory() as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()


async def test_consent_revocation_removes_hint_and_actual_resolver_authority(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        initial = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = initial.items[0].approval_id
        principal = h.context.principal
        command = consent_support._runtime_revoke_command(
            h.keys,
            household_id=principal.household_id,
            guardian_id=principal.subject_id,
            child_id=h.child_id,
            current=h.consent,
        )
        revoked = await h.identity.identity_services.consents.revoke(
            command,
            consent_support._runtime_auth(command, h.clock.now()),
        )
        assert revoked.granted is False

        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "needs_attention"
        assert historical.requires_step_up is False
        async with h.factory() as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()


async def test_full_projected_pending_deadline_gates_empty_filtered_publication(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        entered = asyncio.Event()
        release = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__

        async def gated_exit(self: Any, *args: Any) -> Any:
            entered.set()
            await release.wait()
            return await original_exit(self, *args)

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        try:
            task = asyncio.create_task(
                _reader(h).approvals(
                    h.context,
                    ApprovalFilter(state="approved", kind="provider"),
                )
            )
            await asyncio.wait_for(entered.wait(), 2)
            # The filtered page is empty, but the excluded pending child deadline
            # belongs to the full projected publication boundary.
            with h.database.engine.connect() as tx:
                deadline = tx.exec_driver_sql(
                    "SELECT expires_at FROM memory_proposals WHERE proposal_id=?",
                    (str(h.proposal_id),),
                ).scalar_one()
            boundary = parse_utc_storage(deadline)
            monkeypatch.setattr(h.clock, "now", lambda: boundary)
            release.set()
            with pytest.raises(PermissionError):
                await task
        finally:
            release.set()
            if task is not None and not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize("failure", ("rollback", "exit", "cancel"))
async def test_cleanup_failure_or_cancellation_never_publishes_a_model(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    failure: str,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        rollback = AsyncUnitOfWork.rollback
        exit_ = AsyncUnitOfWork.__aexit__
        entered = asyncio.Event()
        release = asyncio.Event()

        async def failing_rollback(self: Any) -> Any:
            if failure == "rollback":
                raise RuntimeError("rollback gate")
            return await rollback(self)

        async def failing_exit(self: Any, *args: Any) -> Any:
            try:
                entered.set()
                if failure == "cancel":
                    await release.wait()
                result = await exit_(self, *args)
                if failure == "exit":
                    raise RuntimeError("exit gate")
                return result
            finally:
                entered.set()

        monkeypatch.setattr(AsyncUnitOfWork, "rollback", failing_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", failing_exit)
        task: asyncio.Task[Any] | None = None
        try:
            task = asyncio.create_task(_reader(h).approvals(h.context, ApprovalFilter()))
            await asyncio.wait_for(entered.wait(), 2)
            if failure == "cancel":
                task.cancel()
                release.set()
                with pytest.raises(asyncio.CancelledError):
                    await task
            else:
                with pytest.raises(RuntimeError, match=f"{failure} gate"):
                    await task
        finally:
            release.set()
            if task is not None and not task.done():
                task.cancel()
                await asyncio.gather(task, return_exceptions=True)


async def test_corruption_beyond_first_page_and_candidate_overflow_fail_whole_read(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        for _ in range(2):
            await _stage_action(h, "budget")
        with h.database.engine.begin() as tx:
            request_id = tx.exec_driver_sql(
                "SELECT request_id FROM action_approval_request_evidence "
                "ORDER BY request_id DESC LIMIT 1"
            ).scalar_one()
            tx.exec_driver_sql(
                "UPDATE action_approval_request_evidence SET mac=? WHERE request_id=?",
                ("A" * 44, request_id),
            )
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))


async def test_real_reader_order_keeps_publication_after_rollback_and_actual_exit(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        reader = _reader(h)
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        events: list[str] = []

        def wrap_sync(name: str, label: str) -> None:
            original = getattr(views, name)

            def observed(*args: Any, **kwargs: Any) -> Any:
                events.append(label)
                return original(*args, **kwargs)

            monkeypatch.setattr(views, name, observed)

        wrap_sync("load_approval_evidence_data", "stage1")
        wrap_sync("approval_history_support_selection", "selection")
        wrap_sync("load_approval_support_data", "stage2")
        wrap_sync("verify_approval_history", "verify")
        wrap_sync("project_approval_requests", "project")

        authority_type = type(h.owner.auth.sessions)
        original_auth = authority_type.require_sole_current_owner_in_uow

        async def observed_auth(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("auth")
            return await original_auth(self, *args, **kwargs)

        original_assess = ConsentService.assess_latest_in_uow

        async def observed_assess(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("consent")
            return await original_assess(self, *args, **kwargs)

        original_rollback = AsyncUnitOfWork.rollback

        async def observed_rollback(self: Any) -> Any:
            events.append("rollback")
            return await original_rollback(self)

        original_exit = AsyncUnitOfWork.__aexit__

        async def observed_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            events.append("exit")
            return result

        original_seal = OwnerApprovalTokenCipher.seal_request

        def observed_seal(self: Any, *args: Any, **kwargs: Any) -> Any:
            events.append("seal")
            return original_seal(self, *args, **kwargs)

        monkeypatch.setattr(authority_type, "require_sole_current_owner_in_uow", observed_auth)
        monkeypatch.setattr(ConsentService, "assess_latest_in_uow", observed_assess)
        monkeypatch.setattr(AsyncUnitOfWork, "rollback", observed_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", observed_exit)
        monkeypatch.setattr(OwnerApprovalTokenCipher, "seal_request", observed_seal)

        result = await reader.approvals(h.context, ApprovalFilter())
        events.append("returned")

        assert result.items
        assert events.count("auth") == 2
        assert events.count("consent") == 2
        expected = (
            "auth",
            "stage1",
            "selection",
            "stage2",
            "verify",
            "project",
            "consent",
            "consent",
            "auth",
            "rollback",
            "exit",
            "seal",
            "returned",
        )
        positions: list[int] = []
        start = 0
        for label in expected:
            position = events.index(label, start)
            positions.append(position)
            start = position + 1
        assert positions == sorted(positions)


@pytest.mark.parametrize("mutation", ("context", "filter"))
async def test_in_place_caller_mutation_during_read_is_rejected(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    mutation: str,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        filters = ApprovalFilter()
        authority_type = type(h.owner.auth.sessions)
        original = authority_type.require_sole_current_owner_in_uow
        calls = 0

        async def mutate_after_first(self: Any, *args: Any, **kwargs: Any) -> Any:
            nonlocal calls
            exact = await original(self, *args, **kwargs)
            calls += 1
            if calls == 1:
                if mutation == "filter":
                    object.__setattr__(filters, "limit", 2)
                else:
                    principal = h.context.principal
                    object.__setattr__(principal, "session_version", principal.session_version + 1)
            return exact

        monkeypatch.setattr(
            authority_type,
            "require_sole_current_owner_in_uow",
            mutate_after_first,
        )
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, filters)


@pytest.mark.parametrize("movement", ("backward", "non_utc", "session_expired"))
async def test_post_exit_clock_movement_never_publishes(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    movement: str,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        initial = h.clock.now()
        current = initial
        monkeypatch.setattr(h.clock, "now", lambda: current)
        original_exit = AsyncUnitOfWork.__aexit__

        async def move_after_exit(self: Any, *args: Any) -> Any:
            nonlocal current
            result = await original_exit(self, *args)
            current = {
                "backward": initial - timedelta(microseconds=1),
                "non_utc": datetime(2026, 9, 22),
                "session_expired": h.context.principal.idle_expires_at,
            }[movement]
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", move_after_exit)
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())


async def test_queued_contender_waits_for_real_exit_but_can_run_before_public_return(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        exit_entered = asyncio.Event()
        allow_exit = asyncio.Event()
        actual_exit_done = asyncio.Event()
        allow_publication = asyncio.Event()
        contender_started = asyncio.Event()
        contender_acquired = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__
        reader_uow: AsyncUnitOfWork | None = None

        async def gated_exit(self: Any, *args: Any) -> Any:
            nonlocal reader_uow
            if reader_uow is None:
                reader_uow = self
            if self is not reader_uow:
                return await original_exit(self, *args)
            exit_entered.set()
            await allow_exit.wait()
            result = await original_exit(self, *args)
            actual_exit_done.set()
            await allow_publication.wait()
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        reader_task: asyncio.Task[Any] | None = None
        contender_task: asyncio.Task[Any] | None = None

        async def contend() -> None:
            contender_started.set()
            async with h.factory() as uow:
                contender_acquired.set()
                await uow.rollback()

        try:
            reader_task = asyncio.create_task(_reader(h).approvals(h.context, ApprovalFilter()))
            await asyncio.wait_for(exit_entered.wait(), 2)
            contender_task = asyncio.create_task(contend())
            await asyncio.wait_for(contender_started.wait(), 2)
            await asyncio.sleep(0)
            assert not contender_acquired.is_set()
            allow_exit.set()
            await asyncio.wait_for(actual_exit_done.wait(), 2)
            await asyncio.wait_for(contender_acquired.wait(), 2)
            assert reader_task is not None and not reader_task.done()
            allow_publication.set()
            result = await reader_task
            assert result.items
            await contender_task
        finally:
            allow_exit.set()
            allow_publication.set()
            for task in (reader_task, contender_task):
                if task is not None and not task.done():
                    task.cancel()
            await asyncio.gather(
                *(task for task in (reader_task, contender_task) if task is not None),
                return_exceptions=True,
            )


async def test_candidate_overflow_at_4097_fails_before_support_loading(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        draft = await _stage_action(h, "budget")
        with h.database.engine.begin() as tx:
            source = tx.exec_driver_sql(
                "SELECT version,household_id,actor_subject_id,actor_authority_generation,"
                "resource_type,resource_id,resource_scope,session_id,turn_id,idempotency_key,"
                "origin,action_name,required_assurance,policy_version,"
                "parameter_commitment_key_id,parameter_commitment_hmac,created_at,expires_at,"
                "status,execution_receipt_id,"
                "approval_evidence_format FROM action_proposals WHERE id=?",
                (str(draft.proposal_id),),
            ).one()
            # Overflow is a bounded-source negative.  The copied rows deliberately
            # have no success evidence and must be rejected before support loading.
            columns = (
                "id,version,household_id,actor_subject_id,actor_authority_generation,"
                "resource_type,resource_id,resource_scope,session_id,turn_id,idempotency_key,"
                "origin,action_name,required_assurance,policy_version,"
                "parameter_commitment_key_id,parameter_commitment_hmac,created_at,expires_at,"
                "status,execution_receipt_id,"
                "approval_evidence_format"
            )
            for _ in range(4096):
                tx.exec_driver_sql(
                    f"INSERT INTO action_proposals ({columns}) VALUES "
                    f"({','.join('?' for _ in range(22))})",
                    (str(uuid4()), *source),
                )
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))
