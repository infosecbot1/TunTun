"""Connected storage specifications for the owner approval list reader.

The production module is intentionally imported only by ``_reader``.  This keeps
the signed HTTP empty-source test as the first connected RED while Task 6 source is
absent, rather than turning collection into an import-error substitute.
"""

from __future__ import annotations

import asyncio
import importlib
import sys
from datetime import datetime, timedelta
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest
from sqlalchemy import event
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.actions import IdentityActionDraft, MemoryActionDraft
from tuntun_core.adapters.sqlcipher.approval_action_history import SqlActionApprovalClosureWriter
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
)
from tuntun_core.adapters.sqlcipher.owner_approval_tokens import (
    ApprovalHandleTarget,
    OwnerApprovalTokenCipher,
)
from tuntun_core.api.memory_action_mapper import MemoryApproveIntent, MemoryRejectIntent
from tuntun_core.api.owner_admin_dtos import ApprovalFilter
from tuntun_core.services.actions.approval_closures import ApprovalClosureHistory
from tuntun_core.services.actions.approval_evidence import ApprovalRequestKey
from tuntun_core.services.identity.consent import ConsentService
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

from tests.integration.storage import test_child_trial_consent as consent_support
from tests.integration.storage import test_owner_approval_evidence_producers as evidence
from tests.integration.storage.test_owner_memory_mutations import (
    _insert_lifecycle_subject,
    _owner_memory_runtime,
    _prepare,
    _stage_preference,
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
    session_id = getattr(harness, "owner_approval_action_session_id", None)
    if session_id is None:
        device_id, session_id = uuid4(), uuid4()
        with harness.database.engine.begin() as connection:
            connection.exec_driver_sql(
                "INSERT INTO devices "
                "(id,household_id,kind,certificate_fingerprint,signing_public_key,"
                "signing_key_id,last_sequence,paired_at,revoked_at) "
                "VALUES(?,?,?,?,?,?,0,?,NULL)",
                (
                    str(device_id),
                    str(principal.household_id),
                    "reachy-mini",
                    f"owner-approval-{device_id}",
                    b"o" * 32,
                    "owner-approval-action-test-v1",
                    utc_storage(harness.clock.now()),
                ),
            )
            connection.exec_driver_sql(
                "INSERT INTO sessions "
                "(id,household_id,device_id,state,speaker_subject_id,opened_at,"
                "last_activity_at,closed_at) VALUES(?,?,?,'active',?,?,?,NULL)",
                (
                    str(session_id),
                    str(principal.household_id),
                    str(device_id),
                    str(principal.subject_id),
                    utc_storage(harness.clock.now()),
                    utc_storage(harness.clock.now()),
                ),
            )
        harness.owner_approval_action_session_id = session_id
    return SimpleNamespace(
        engine=harness.database.engine,
        factory=harness.factory,
        identity=harness.identity,
        runtime=harness.actions,
        clock=harness.clock,
        household=principal.household_id,
        actor=principal.subject_id,
        session=session_id,
    )


def _action_draft(harness: Any, kind: str, producer: Any) -> tuple[Any, Any]:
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
    return draft, context


async def _stage_action_in_uow(
    harness: Any,
    uow: Any,
    kind: str,
    *,
    producer: Any,
) -> Any:
    draft, context = _action_draft(harness, kind, producer)
    receipt = await producer.runtime.local_action_sources.issue_in_uow(
        uow,
        context,
        origin="local",
    )
    producer.runtime.action_provenance.attach_local(
        draft,
        context,
        source_receipt_id=receipt,
        origin="local",
    )
    await producer.runtime.action_proposals.stage_in_uow(uow, draft, context)
    return draft


async def _stage_action(harness: Any, kind: str) -> Any:
    producer = _producer(harness)
    async with harness.factory() as uow:
        try:
            draft = await _stage_action_in_uow(
                harness,
                uow,
                kind,
                producer=producer,
            )
            await uow.commit()
            return draft
        except BaseException:
            await uow.rollback()
            raise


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


async def _finish_pending_tasks(
    *tasks: asyncio.Task[Any] | None,
    handled: set[asyncio.Task[Any]] | frozenset[asyncio.Task[Any]] = frozenset(),
) -> None:
    primary = sys.exception()
    owned = tuple(dict.fromkeys(task for task in tasks if task is not None))
    unhandled = tuple(task for task in owned if task not in handled)
    for task in unhandled:
        if task.done():
            continue
        task.cancel()
    results = await asyncio.gather(*unhandled, return_exceptions=True)
    failures = [
        result
        for result in results
        if isinstance(result, BaseException) and not isinstance(result, asyncio.CancelledError)
    ]
    if not failures:
        return
    if primary is not None:
        for failure in failures:
            primary.add_note(
                f"owner approval task cleanup raised {type(failure).__name__}: {failure}"
            )
        return
    first, *rest = failures
    for failure in rest:
        first.add_note(
            f"additional owner approval task cleanup raised {type(failure).__name__}: {failure}"
        )
    raise first


async def test_finish_pending_tasks_observes_done_and_secondary_failures() -> None:
    async def fail(message: str) -> None:
        raise RuntimeError(message)

    early = asyncio.create_task(fail("early worker failure"))
    await asyncio.sleep(0)
    assert early.done()
    with pytest.raises(RuntimeError, match="early worker failure"):
        await _finish_pending_tasks(early)

    first = asyncio.create_task(fail("first cleanup failure"))
    second = asyncio.create_task(fail("second cleanup failure"))
    await asyncio.sleep(0)
    captured_primary: ValueError | None = None
    try:
        raise ValueError("primary gate failure")
    except ValueError as primary:
        captured_primary = primary
        await _finish_pending_tasks(first, second)
    assert captured_primary is not None
    notes = tuple(getattr(captured_primary, "__notes__", ()))
    assert any("first cleanup failure" in note for note in notes)
    assert any("second cleanup failure" in note for note in notes)

    release = asyncio.Event()

    async def wait_for_release() -> None:
        await release.wait()

    cancelled = asyncio.create_task(wait_for_release())
    handled: set[asyncio.Task[Any]] = set()
    cancelled.cancel()
    release.set()
    try:
        with pytest.raises(asyncio.CancelledError):
            await cancelled
    finally:
        handled.add(cancelled)
    await _finish_pending_tasks(cancelled, handled=handled)


@pytest.mark.parametrize(
    ("count", "expected"),
    (
        (None, "unavailable"),
        (0, "none"),
        (1, "single"),
        (2, "few"),
        (3, "few"),
        (4, "few"),
        (5, "few"),
        (6, "few"),
        (7, "few"),
        (8, "few"),
        (9, "few"),
        (10, "many"),
        (4096, "many"),
    ),
)
async def test_reader_count_impact_mapping_only(count: int | None, expected: str) -> None:
    # Mapping vocabulary is broader than today's signed producer cohorts. Keep this
    # private-helper test separate from the real producer integration below.
    views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
    assert views._count_impact(count) == expected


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
                assert resolved.proposal.proposal_id == h.proposal_id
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
        ordered = tuple(
            (
                item.created_at,
                target.key.namespace,
                target.key.request_id.bytes,
                target.key.version,
            )
            for item in page.items
            for target in (_cipher(h).open_request(h.context, item.approval_id, now=h.clock.now()),)
        )
        assert len({value[0] for value in ordered}) == 1
        assert ordered == tuple(sorted(ordered))
        assert {value[3] for value in ordered} == {1}

        by_kind = {item.kind: item for item in page.items}
        assert by_kind["memory"].count_impact == "single"
        assert by_kind["identity_enrollment"].count_impact == "single"
        assert {
            by_kind[kind].count_impact for kind in ("budget", "provider", "sensitive_change")
        } == {"unavailable"}
        elevated = {
            "confirmed",
            "pin_verified",
            "passkey_verified",
            "recovery_verified",
        }
        non_guardian_step_up: list[bool] = []
        for item in page.items:
            target = _cipher(h).open_request(
                h.context,
                item.approval_id,
                now=h.clock.now(),
            )
            signed = evidence._open(
                await evidence._sealed(_producer(h), target.key.namespace, target.key.request_id)
            )
            assert (item.risk, item.sensitivity, item.storage_impact) == (
                signed.risk,
                signed.sensitivity,
                signed.storage_impact,
            )
            assert signed.storage_impact == "unavailable"
            assert signed.direct_target_count in (None, 1)
            assert item.count_impact == (
                "single" if signed.direct_target_count == 1 else "unavailable"
            )
            if target.key.namespace == "action":
                expected_step_up = signed.required_assurance.value in elevated
                assert item.requires_step_up is expected_step_up
                non_guardian_step_up.append(expected_step_up)
        assert any(non_guardian_step_up)

        one = ApprovalFilter(limit=1)
        first = await reader.approvals(h.context, one)
        assert len(first.items) == 1 and first.next_cursor is not None
        first_key = (
            _cipher(h).open_request(h.context, first.items[0].approval_id, now=h.clock.now()).key
        )
        traversed = [
            (
                first.items[0].created_at,
                first_key.namespace,
                first_key.request_id.bytes,
                first_key.version,
            )
        ]
        cursor = first.next_cursor
        first_boundary = _cipher(h).open_cursor(h.context, one, cursor, now=h.clock.now())
        assert first_boundary.created_at == first.items[0].created_at
        assert first_boundary.key == first_key
        while cursor is not None:
            current = await reader.approvals(h.context, ApprovalFilter(limit=1, cursor=cursor))
            traversed.extend(
                (
                    item.created_at,
                    target.key.namespace,
                    target.key.request_id.bytes,
                    target.key.version,
                )
                for item in current.items
                for target in (
                    _cipher(h).open_request(
                        h.context,
                        item.approval_id,
                        now=h.clock.now(),
                    ),
                )
            )
            cursor = current.next_cursor
            if cursor is not None:
                current_key = (
                    _cipher(h)
                    .open_request(h.context, current.items[-1].approval_id, now=h.clock.now())
                    .key
                )
                boundary = _cipher(h).open_cursor(h.context, one, cursor, now=h.clock.now())
                assert boundary.created_at == current.items[-1].created_at
                assert boundary.key == current_key
        assert tuple(traversed) == ordered
        assert len(traversed) == len(set(traversed)) == len(page.items)

        pending = await reader.approvals(h.context, ApprovalFilter(state="pending", limit=100))
        assert len(pending.items) == len(page.items)
        approved = await reader.approvals(h.context, ApprovalFilter(state="approved", limit=100))
        assert approved.items == ()
        known_risk = next(item.risk for item in page.items if item.risk != "unavailable")
        selected_risk = await reader.approvals(
            h.context, ApprovalFilter(risk=known_risk, limit=100)
        )
        assert selected_risk.items
        assert {item.risk for item in selected_risk.items} == {known_risk}

        changed_principal = h.context.principal.model_copy(update={"admin_session_id": uuid4()})
        changed_context = type(h.context)(principal=changed_principal)
        with pytest.raises((PermissionError, ValueError)):
            await reader.approvals(
                changed_context,
                ApprovalFilter(limit=1, cursor=first.next_cursor),
            )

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
        with pytest.raises((PermissionError, ValueError)):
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
    monkeypatch: pytest.MonkeyPatch,
    reject: bool,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        current = h.clock.now()
        monkeypatch.setattr(h.clock, "now", lambda: current)
        intent, key, prepared = await _prepare(
            h,
            intent_type=MemoryRejectIntent if reject else MemoryApproveIntent,
        )
        issued_at = current
        current += timedelta(seconds=1)
        grant = await _verify(h, prepared, key)
        current += timedelta(seconds=1)
        receipt = await h.owner.mutations.execute(
            h.context,
            intent,
            key,
            grant.step_up_grant_id,
        )
        with h.database.engine.connect() as tx:
            consumed = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(grant.step_up_grant_id),),
            ).scalar_one()
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (item,) = page.items
        expected_state = "rejected" if reject else "approved"
        assert item.state == expected_state
        selected = await _reader(h).approvals(
            h.context,
            ApprovalFilter(state=expected_state),
        )
        assert len(selected.items) == 1 and selected.items[0].state == expected_state
        other = await _reader(h).approvals(
            h.context,
            ApprovalFilter(state="approved" if reject else "rejected"),
        )
        assert other.items == ()
        assert item.reviewed_at is not None
        assert (
            item.reviewed_at.isoformat(timespec="microseconds").replace("+00:00", "Z") == consumed
        )
        assert issued_at < item.reviewed_at == current
        assert item.requires_step_up is False
        assert item.expires_at is not None
        target = _cipher(h).open_request(h.context, item.approval_id, now=h.clock.now())
        assert target.pending_at_issuance is False
        assert target.expires_at == min(
            h.clock.now() + timedelta(minutes=5),
            h.context.principal.idle_expires_at,
            h.context.principal.absolute_expires_at,
        )

        current += timedelta(seconds=1)
        retry_at = current
        assert (
            await h.owner.mutations.execute(
                h.context,
                intent,
                key,
                grant.step_up_grant_id,
            )
            == receipt
        )

        # A later closure cannot rewrite an authenticated human decision.
        current += timedelta(seconds=1)
        closure_at = current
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
                        closed_at=closure_at,
                    )
                )
                await uow.commit()
            except BaseException:
                await uow.rollback()
                raise
        again = await _reader(h).approvals(h.context, ApprovalFilter())
        assert item.reviewed_at < retry_at < closure_at
        assert again.items[0].state == item.state
        assert again.items[0].reviewed_at == item.reviewed_at


async def test_expired_closed_and_independent_memory_actions_are_not_folded_incorrectly(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        delete = await _stage_action(h, "memory.delete")
        export = await _stage_action(h, "memory.export")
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
        cancel = await _stage_action(h, "identity_enrollment")
        budget = await _stage_action(h, "budget")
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
        states = {item.state for item in page.items}
        assert {"expired", "closed"} <= states
        assert all(
            item.reviewed_at is None for item in page.items if item.state in {"expired", "closed"}
        )
        for state in ("expired", "closed"):
            selected = await _reader(h).approvals(
                h.context,
                ApprovalFilter(state=state, limit=100),
            )
            assert selected.items and {item.state for item in selected.items} == {state}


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


@pytest.mark.parametrize(
    "change",
    ("guardian", "authority_generation"),
)
async def test_stale_issued_hint_is_denied_after_guardian_or_authority_change(
    migrated_database: Any,
    change: str,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id
        with h.database.engine.begin() as tx:
            if change == "guardian":
                other = uuid4()
                _insert_lifecycle_subject(
                    tx,
                    household_id=h.context.principal.household_id,
                    subject_id=other,
                )
                changed = tx.exec_driver_sql(
                    "UPDATE subjects SET guardian_id=? WHERE id=?",
                    (str(other), str(h.child_id)),
                ).rowcount
            else:
                changed = tx.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
                    (str(h.child_id),),
                ).rowcount
            assert changed == 1
        historical = await _reader(h).approvals(h.context, ApprovalFilter())
        assert historical.items[0].summary != "approval.memory.guardian_review"
        assert historical.items[0].requires_step_up is False
        async with h.factory() as uow:
            try:
                with pytest.raises(PermissionError):
                    await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
            finally:
                await uow.rollback()


async def test_immutable_captured_operation_conflict_fails_whole_page(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        target = uuid4()
        with h.database.engine.begin() as tx:
            changed = tx.exec_driver_sql(
                "UPDATE memory_proposal_child_authorities "
                "SET operation='replace',target_memory_id=?,target_memory_version=1 "
                "WHERE proposal_id=? AND proposal_version=1",
                (str(target), str(h.proposal_id)),
            ).rowcount
            assert changed == 1
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())


async def test_large_valid_current_authority_generation_is_ordinary_history(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        large_generation = 2**53 + 1
        with h.database.engine.begin() as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=? WHERE id=?",
                (large_generation, str(h.child_id)),
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.requires_step_up is False


async def test_large_raw_guardian_generation_is_ordinary_without_consent_hint(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        large_generation = 2**53 + 1
        with h.database.engine.begin() as tx:
            changed = tx.exec_driver_sql(
                "UPDATE subjects SET guardian_generation=? WHERE id=?",
                (large_generation, str(h.child_id)),
            ).rowcount
            assert changed == 1
        page = await _reader(h).approvals(h.context, ApprovalFilter())
        (historical,) = page.items
        assert historical.summary != "approval.memory.guardian_review"
        assert historical.consent_health == "unavailable"
        assert historical.requires_step_up is False


async def test_current_schema_rejects_version_two_and_preserves_version_one_handle(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        first = await _reader(h).approvals(h.context, ApprovalFilter())
        handle = first.items[0].approval_id

        def relational_snapshot() -> tuple[tuple[Any, ...], ...]:
            with h.database.engine.connect() as tx:
                return tuple(
                    tuple(row)
                    for row in tx.exec_driver_sql(
                        "SELECT 'proposal',proposal_version FROM memory_proposals "
                        "WHERE proposal_id=? UNION ALL "
                        "SELECT 'authority',proposal_version "
                        "FROM memory_proposal_child_authorities WHERE proposal_id=? UNION ALL "
                        "SELECT 'evidence',request_version "
                        "FROM memory_approval_request_evidence WHERE request_id=? "
                        "ORDER BY 1",
                        (str(h.proposal_id), str(h.proposal_id), str(h.proposal_id)),
                    ).all()
                )

        before = relational_snapshot()
        assert before == (("authority", 1), ("evidence", 1), ("proposal", 1))
        with pytest.raises(IntegrityError), h.database.engine.begin() as tx:
            tx.exec_driver_sql(
                "UPDATE memory_proposals SET proposal_version=2 WHERE proposal_id=?",
                (str(h.proposal_id),),
            )
        assert relational_snapshot() == before

        invalid_key = object.__new__(ApprovalRequestKey)
        object.__setattr__(invalid_key, "namespace", "memory")
        object.__setattr__(invalid_key, "request_id", h.proposal_id)
        object.__setattr__(invalid_key, "version", 2)
        with pytest.raises(ValueError):
            invalid_key.__post_init__()
        invalid_target = object.__new__(ApprovalHandleTarget)
        object.__setattr__(invalid_target, "key", invalid_key)
        object.__setattr__(invalid_target, "target_id", h.child_id)
        object.__setattr__(invalid_target, "pending_at_issuance", True)
        object.__setattr__(
            invalid_target,
            "expires_at",
            min(
                h.clock.now() + timedelta(minutes=1),
                h.context.principal.idle_expires_at,
                h.context.principal.absolute_expires_at,
            ),
        )
        with pytest.raises(ValueError):
            _cipher(h).seal_request(h.context, invalid_target)

        async with h.factory() as uow:
            try:
                current = await h.owner.memory_approvals.resolve_in_uow(uow, h.context, handle)
                assert current.proposal.proposal_id == h.proposal_id
            finally:
                await uow.rollback()


async def test_consent_revocation_removes_hint_and_actual_resolver_authority(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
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
        monkeypatch.setattr(h.clock, "now", lambda: revoked.created_at)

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
        handled: set[asyncio.Task[Any]] = set()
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
            try:
                with pytest.raises(PermissionError):
                    await task
            finally:
                handled.add(task)
        finally:
            release.set()
            await _finish_pending_tasks(task, handled=handled)


async def test_same_presentation_with_changed_exact_current_facts_is_rejected(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        original = ConsentService.assess_latest_in_uow
        calls = 0

        async def drift_after_first_assessment(
            self: Any,
            uow: Any,
            *args: Any,
            **kwargs: Any,
        ) -> Any:
            nonlocal calls
            assessment = await original(self, uow, *args, **kwargs)
            calls += 1
            if calls == 1:
                changed = await uow.run_sync(
                    lambda tx: (
                        tx.exec_driver_sql(
                            "UPDATE subjects SET authority_generation=authority_generation+1 "
                            "WHERE id=?",
                            (str(h.context.principal.subject_id),),
                        ).rowcount
                    )
                )
                assert changed == 1
            return assessment

        monkeypatch.setattr(
            ConsentService,
            "assess_latest_in_uow",
            drift_after_first_assessment,
        )
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, ApprovalFilter())
        assert calls == 2


async def test_consent_next_change_equality_after_actual_exit_never_publishes(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        assert h.consent.expires_at is not None
        boundary = h.consent.expires_at
        assert boundary - h.consent.created_at == timedelta(days=365)
        current = boundary - timedelta(minutes=1)
        principal = h.context.principal.model_copy(
            update={
                "admin_session_id": uuid4(),
                "authenticated_at": current,
                "idle_expires_at": current + timedelta(minutes=15),
                "absolute_expires_at": current + timedelta(hours=8),
            }
        )
        with h.database.engine.begin() as tx:
            credential_id, credential_version = tx.exec_driver_sql(
                "SELECT id,credential_version FROM webauthn_credentials "
                "WHERE household_id=? AND subject_id=? AND revoked_at IS NULL",
                (str(principal.household_id), str(principal.subject_id)),
            ).one()
            tx.exec_driver_sql(
                "INSERT INTO admin_sessions "
                "(id,household_id,subject_id,auth_grant_id,owner_generation,profile_version,"
                "session_version,access_mode,authenticated_at,idle_expires_at,"
                "absolute_expires_at,revoked_at) VALUES (?,?,?,?,?,?,?,?,?,?,?,NULL)",
                (
                    str(principal.admin_session_id),
                    str(principal.household_id),
                    str(principal.subject_id),
                    None,
                    principal.owner_generation,
                    principal.profile_version,
                    principal.session_version,
                    principal.access_mode,
                    utc_storage(principal.authenticated_at),
                    utc_storage(principal.idle_expires_at),
                    utc_storage(principal.absolute_expires_at),
                ),
            )
            tx.exec_driver_sql(
                "INSERT INTO webauthn_session_authorities "
                "(admin_session_id,credential_id,credential_version,created_at) "
                "VALUES (?,?,?,?)",
                (
                    str(principal.admin_session_id),
                    str(credential_id),
                    credential_version,
                    utc_storage(current),
                ),
            )
        h.context = type(h.context)(principal=principal)
        monkeypatch.setattr(h.clock, "now", lambda: current)
        h.proposal_id = await _stage_preference(h)
        with h.database.engine.connect() as tx:
            fresh_deadline = parse_utc_storage(
                tx.exec_driver_sql(
                    "SELECT expires_at FROM memory_proposals WHERE proposal_id=?",
                    (str(h.proposal_id),),
                ).scalar_one()
            )
            all_deadlines = tuple(
                parse_utc_storage(str(row[0]))
                for row in tx.exec_driver_sql(
                    "SELECT expires_at FROM memory_proposals WHERE household_id=? "
                    "UNION ALL SELECT expires_at FROM action_proposals WHERE household_id=?",
                    (str(principal.household_id), str(principal.household_id)),
                ).all()
            )
        live_request_deadlines = tuple(deadline for deadline in all_deadlines if deadline > current)
        assert fresh_deadline in live_request_deadlines
        assert live_request_deadlines
        assert all(deadline > boundary for deadline in live_request_deadlines)
        assert principal.idle_expires_at > boundary
        assert principal.absolute_expires_at > boundary

        entered = asyncio.Event()
        release = asyncio.Event()
        original_exit = AsyncUnitOfWork.__aexit__

        async def gated_exit(self: Any, *args: Any) -> Any:
            result = await original_exit(self, *args)
            entered.set()
            await release.wait()
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", gated_exit)
        task: asyncio.Task[Any] | None = None
        handled: set[asyncio.Task[Any]] = set()
        try:
            task = asyncio.create_task(_reader(h).approvals(h.context, ApprovalFilter()))
            await asyncio.wait_for(entered.wait(), 2)
            monkeypatch.setattr(h.clock, "now", lambda: boundary)
            release.set()
            try:
                with pytest.raises(PermissionError):
                    await task
            finally:
                handled.add(task)
        finally:
            release.set()
            await _finish_pending_tasks(task, handled=handled)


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
                    try:
                        await release.wait()
                    except asyncio.CancelledError as primary:
                        try:
                            await exit_(self, *args)
                        except BaseException as cleanup:
                            primary.add_note(
                                "owner approval cancellation cleanup raised "
                                f"{type(cleanup).__name__}: {cleanup}"
                            )
                        raise primary
                result = await exit_(self, *args)
                if failure == "exit":
                    raise RuntimeError("exit gate")
                return result
            finally:
                entered.set()

        monkeypatch.setattr(AsyncUnitOfWork, "rollback", failing_rollback)
        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", failing_exit)
        task: asyncio.Task[Any] | None = None
        handled: set[asyncio.Task[Any]] = set()
        try:
            task = asyncio.create_task(_reader(h).approvals(h.context, ApprovalFilter()))
            await asyncio.wait_for(entered.wait(), 2)
            if failure == "cancel":
                task.cancel()
                release.set()
                try:
                    with pytest.raises(asyncio.CancelledError):
                        await task
                finally:
                    handled.add(task)

                async def acquire_after_cancel() -> None:
                    async with h.factory() as probe:
                        await probe.rollback()

                await asyncio.wait_for(acquire_after_cancel(), 2)
            else:
                try:
                    with pytest.raises(RuntimeError, match=f"{failure} gate"):
                        await task
                finally:
                    handled.add(task)
        finally:
            release.set()
            await _finish_pending_tasks(task, handled=handled)


@pytest.mark.parametrize(
    "operation",
    ("load_approval_evidence_data", "load_approval_support_data"),
)
async def test_stage_worker_failure_never_publishes_a_model(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    operation: str,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        original_run_sync = AsyncUnitOfWork.run_sync
        inside_worker_boundary = False
        observed_failure = False

        async def marked_run_sync(self: Any, work: Any) -> Any:
            nonlocal inside_worker_boundary
            inside_worker_boundary = True
            try:
                return await original_run_sync(self, work)
            finally:
                inside_worker_boundary = False

        def fail_in_worker(*_args: Any, **_kwargs: Any) -> Any:
            nonlocal observed_failure
            assert inside_worker_boundary
            observed_failure = True
            raise RuntimeError(f"{operation} worker gate")

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", marked_run_sync)
        monkeypatch.setattr(views, operation, fail_in_worker)
        with pytest.raises(RuntimeError, match=f"{operation} worker gate"):
            await _reader(h).approvals(h.context, ApprovalFilter())
        assert observed_failure is True


async def test_corruption_beyond_first_page_and_candidate_overflow_fail_whole_read(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        for _ in range(2):
            await _stage_action(h, "budget")
        with h.database.engine.begin() as tx:
            row = tuple(
                tx.exec_driver_sql(
                    "SELECT request_id,request_version,payload,key_id,mac "
                    "FROM action_approval_request_evidence "
                    "ORDER BY request_id DESC LIMIT 1"
                ).one()
            )
            deleted = tx.exec_driver_sql(
                "DELETE FROM action_approval_request_evidence WHERE request_id=?",
                (row[0],),
            ).rowcount
            assert deleted == 1
            tx.exec_driver_sql(
                "INSERT INTO action_approval_request_evidence "
                "(request_id,request_version,payload,key_id,mac) VALUES(?,?,?,?,?)",
                (*row[:-1], "A" * 43 + "="),
            )
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))


@pytest.mark.parametrize("damage", ("detached_prepared_binding", "changed_grant_time"))
async def test_stage_two_dangling_or_tampered_support_fails_whole_read(
    migrated_database: Any,
    damage: str,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        grant, _receipt = await _decide_child(h)
        with h.database.engine.begin() as tx:
            if damage == "detached_prepared_binding":
                changed = tx.exec_driver_sql(
                    "UPDATE prepared_mutations SET idempotency_key=?",
                    (str(uuid4()),),
                ).rowcount
            else:
                consumed = tx.exec_driver_sql(
                    "SELECT consumed_at FROM authentication_grants WHERE id=?",
                    (str(grant.step_up_grant_id),),
                ).scalar_one()
                changed = tx.exec_driver_sql(
                    "UPDATE authentication_grants SET consumed_at=? WHERE id=?",
                    (
                        utc_storage(parse_utc_storage(consumed) + timedelta(microseconds=1)),
                        str(grant.step_up_grant_id),
                    ),
                ).rowcount
            assert changed >= 1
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


@pytest.mark.parametrize(
    "movement",
    ("backward", "non_utc", "idle_expired", "absolute_expired"),
)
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
                "idle_expired": h.context.principal.idle_expires_at,
                "absolute_expired": h.context.principal.absolute_expires_at,
            }[movement]
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", move_after_exit)
        with pytest.raises((PermissionError, ValueError)):
            await _reader(h).approvals(h.context, ApprovalFilter())


@pytest.mark.parametrize(
    "samples",
    (
        (timedelta(0), timedelta(seconds=2), timedelta(seconds=1), timedelta(seconds=1)),
        (timedelta(0), timedelta(seconds=1), timedelta(seconds=3), timedelta(seconds=2)),
    ),
)
async def test_every_clock_sample_is_chained_to_its_immediate_predecessor(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    samples: tuple[timedelta, timedelta, timedelta, timedelta],
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        initial = h.clock.now()
        clock_samples = iter(initial + offset for offset in samples)
        monkeypatch.setattr(h.clock, "now", lambda: next(clock_samples))
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, ApprovalFilter())


@pytest.mark.parametrize("minted", ("handle", "cursor"))
async def test_final_sample_cannot_equal_any_minted_token_expiry(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
    minted: str,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        initial = h.clock.now()
        observed = initial
        filters = ApprovalFilter()
        if minted == "handle":
            await _decide_child(h)
        else:
            await _stage_action(h, "budget")
            await _stage_action(h, "provider")
            observed += timedelta(minutes=6)
            filters = ApprovalFilter(limit=1)
        samples = iter((observed, observed, observed, observed + timedelta(minutes=5)))
        monkeypatch.setattr(h.clock, "now", lambda: next(samples))
        with pytest.raises(PermissionError):
            await _reader(h).approvals(h.context, filters)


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
        handled: set[asyncio.Task[Any]] = set()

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
            try:
                result = await reader_task
            finally:
                handled.add(reader_task)
            assert result.items
            try:
                await contender_task
            finally:
                handled.add(contender_task)
        finally:
            allow_exit.set()
            allow_publication.set()
            await _finish_pending_tasks(reader_task, contender_task, handled=handled)


async def test_candidate_overflow_at_4097_fails_before_support_loading(
    migrated_database: Any,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        original_stage_one = views.load_approval_evidence_data
        original_support = views.load_approval_support_data
        original_selection = views.approval_history_support_selection
        stage_one_started = False
        stage_one_completed = False
        selection_called = False
        support_called = False

        def observed_stage_one(*args: Any, **kwargs: Any) -> Any:
            nonlocal stage_one_started, stage_one_completed
            stage_one_started = True
            result = original_stage_one(*args, **kwargs)
            stage_one_completed = True
            return result

        def observed_selection(*args: Any, **kwargs: Any) -> Any:
            nonlocal selection_called
            selection_called = True
            return original_selection(*args, **kwargs)

        def observed_support(*args: Any, **kwargs: Any) -> Any:
            nonlocal support_called
            support_called = True
            return original_support(*args, **kwargs)

        monkeypatch.setattr(views, "load_approval_evidence_data", observed_stage_one)
        monkeypatch.setattr(views, "approval_history_support_selection", observed_selection)
        monkeypatch.setattr(views, "load_approval_support_data", observed_support)
        draft = await _stage_action(h, "budget")
        with h.database.engine.begin() as tx:
            baseline_candidates = int(
                tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                    "(SELECT COUNT(*) FROM memory_proposals)"
                ).scalar_one()
            )
            assert 1 <= baseline_candidates < 4097
            persisted_columns = tuple(
                str(row[1])
                for row in tx.exec_driver_sql("PRAGMA table_xinfo(action_proposals)").all()
                if row[1] != "id" and row[6] == 0
            )
            source = dict(
                tx.exec_driver_sql(
                    f"SELECT {','.join(persisted_columns)} FROM action_proposals WHERE id=?",
                    (str(draft.proposal_id),),
                )
                .mappings()
                .one()
            )
            # Overflow is a bounded-source negative.  The copied rows deliberately
            # have no success evidence and must be rejected before support loading.
            columns = ("id", *persisted_columns)
            for _ in range(4097 - baseline_candidates):
                values = tuple(
                    str(uuid4()) if name == "idempotency_key" else source[name]
                    for name in persisted_columns
                )
                tx.exec_driver_sql(
                    f"INSERT INTO action_proposals ({','.join(columns)}) VALUES "
                    f"({','.join('?' for _ in columns)})",
                    (str(uuid4()), *values),
                )
            exact_candidates = int(
                tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                    "(SELECT COUNT(*) FROM memory_proposals)"
                ).scalar_one()
            )
            assert exact_candidates == 4097
        with pytest.raises(ValueError):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))
        assert stage_one_started is True
        assert stage_one_completed is False
        assert selection_called is False
        assert support_called is False


async def test_cumulative_support_overflow_at_4097_uses_actual_signed_producers(
    migrated_database: Any,
) -> None:
    async with _owner_memory_runtime(migrated_database) as h:
        await _decide_child(h)

        def counts() -> tuple[int, int, int]:
            with h.database.engine.connect() as tx:
                candidates = tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_proposals)+"
                    "(SELECT COUNT(*) FROM memory_proposals)"
                ).scalar_one()
                evidence_rows = tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM action_approval_request_evidence)+"
                    "(SELECT COUNT(*) FROM action_approval_event_evidence)+"
                    "(SELECT COUNT(*) FROM memory_approval_request_evidence)+"
                    "(SELECT COUNT(*) FROM memory_approval_event_evidence)"
                ).scalar_one()
                selected_support = tx.exec_driver_sql(
                    "SELECT (SELECT COUNT(*) FROM prepared_mutations)+"
                    "(SELECT COUNT(*) FROM authentication_grants)"
                ).scalar_one()
            return int(candidates), int(evidence_rows), int(selected_support)

        candidates, evidence_rows, selected_support = counts()
        assert candidates <= evidence_rows < 4096
        assert selected_support >= 1
        # Every filler is staged through the real local-source and proposal
        # producers, which create its authenticated request envelope. No copied or
        # forged success evidence is used to reach the stage-1 support ceiling.
        remaining = 4096 - evidence_rows
        producer = _producer(h)
        while remaining:
            batch = min(remaining, 128)
            async with h.factory() as uow:
                try:
                    for _ in range(batch):
                        await _stage_action_in_uow(
                            h,
                            uow,
                            "budget",
                            producer=producer,
                        )
                    await uow.commit()
                except BaseException:
                    await uow.rollback()
                    raise
            remaining -= batch

        candidates, evidence_rows, selected_support = counts()
        assert candidates <= 4096
        assert evidence_rows == 4096
        assert selected_support >= 1
        views = importlib.import_module("tuntun_core.adapters.sqlcipher.owner_approval_views")
        with h.database.engine.connect() as tx:
            stage_one = views.load_approval_evidence_data(
                tx,
                h.context.principal.household_id,
                h.clock.now(),
            )
            selection = views.approval_history_support_selection(
                views.approval_history_snapshot_from_data(stage_one),
                keys=_history_keys(h),
            )
            assert selection[2] == 4096
            assert any(selection[3:])
            with pytest.raises(
                ValueError,
                match="owner_approval_snapshot_support_overflow",
            ):
                views.load_approval_support_data(tx, selection)
        with pytest.raises(ValueError, match="owner_approval_snapshot_support_overflow"):
            await _reader(h).approvals(h.context, ApprovalFilter(limit=1))
