"""Real direct-memory authentication, history, and atomicity proofs."""

from __future__ import annotations

import asyncio
from datetime import timedelta
from typing import Any, cast
from uuid import UUID, uuid4

import pytest
from sqlalchemy import event
from tuntun_contracts.memory import DecideMemoryProposal, MemoryProposalDraft, SemanticContent
from tuntun_contracts.policy import (
    AssuranceLevel,
    AuthContext,
    AuthenticationRequest,
    AuthenticationResponse,
)
from tuntun_core.adapters.sqlcipher.approval_evidence import ApprovalEvidenceRepository
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.memory_repository import SqlMemoryRepository
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
    SealedApprovalEvidence,
)
from tuntun_core.services.actions.parameter_binding import ActionBindingVerifier
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.memory.direct_approval_history import DirectMemoryApprovalHistory
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork

from tests import owner_lockout_support as lockout_support
from tests.fixtures.owner_lockout_custody import require_owner_observation
from tests.identity_support import task1_test_identity_keys
from tests.integration.memory.test_sql_memory import (
    ACTION_PARAMETER_KEY_ID,
    ACTION_PARAMETER_ROOT,
    COMMITMENT,
    NOW,
    RECEIPT_KEY_ID,
    RECEIPT_ROOT,
    SUBJECT_ID,
    _approved_memory,
    _auth,
    _Clock,
    _context,
    _decision_commitment,
    _decision_verifier,
    _draft,
    _proposal_service,
    _uow_factory,
)
from tests.integration.memory.test_sql_memory import memory_database as memory_database
from tests.integration.storage.test_owner_approval_evidence_producers import (
    _accepted_action_memory_production,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    head_sqlcipher_engine as head_sqlcipher_engine,
)
from tests.integration.storage.test_owner_approval_evidence_producers import (
    production as production,
)

__all__ = ["head_sqlcipher_engine", "memory_database", "production"]

pytest_plugins = ("tests.owner_lockout_support",)


def _signer() -> ApprovalEvidenceCommitments:
    return ApprovalEvidenceCommitments(
        PrivateCommitmentService(task1_test_identity_keys().action_parameters)
    )


def _authentication(factory: Any, clock: _Clock) -> LocalAuthenticationService:
    return LocalAuthenticationService(
        factory,
        clock,
        ActionBindingVerifier(),
        _decision_verifier(),
        secret_root=RECEIPT_ROOT,
        secret_key_id=RECEIPT_KEY_ID,
        binding_root=ACTION_PARAMETER_ROOT,
        binding_key_id=ACTION_PARAMETER_KEY_ID,
    )


def _service(factory: Any, clock: _Clock):
    return _proposal_service(
        factory,
        SqlMemoryRepository(factory, clock),
        clock,
        decision_parameter_verifier=_decision_verifier(),
    )


async def _issue(
    authentication: LocalAuthenticationService,
    candidate: AuthContext,
    clock: _Clock,
):
    assert candidate.subject_id is not None
    assert candidate.assurance is AssuranceLevel.CONFIRMED
    challenge = await authentication.start(
        AuthenticationRequest(
            subject_id=candidate.subject_id,
            binding=candidate.binding,
            requested_assurance=AssuranceLevel.CONFIRMED,
        )
    )
    return await authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response="CONFIRM",
            occurred_at=clock.now(),
        )
    )


async def _consume(
    authentication: LocalAuthenticationService,
    factory: Any,
    candidate: AuthContext,
    clock: _Clock,
) -> AuthContext:
    grant = await _issue(authentication, candidate, clock)
    async with factory() as uow:
        context = await authentication.consume_in_uow(
            cast(IdentityUnitOfWork, uow), grant.grant_id, candidate.binding
        )
        await uow.commit()
    return context


async def _consume_for_service(
    service: Any,
    factory: Any,
    candidate: AuthContext,
    clock: _Clock,
) -> AuthContext:
    assert type(service._authentication) is LocalAuthenticationService
    return await _consume(service._authentication, factory, candidate, clock)


def _command(draft: MemoryProposalDraft, mode: str = "approve") -> DecideMemoryProposal:
    edited = (
        SemanticContent(kind="semantic", subject="tea", predicate="likes", object="mint")
        if mode == "edit_approve"
        else None
    )
    command = DecideMemoryProposal(
        proposal_id=draft.proposal_id,
        decision="reject" if mode == "reject" else "approve",
        edited_content=edited,
        expected_version=1,
    )
    if edited is not None:
        command = command.model_copy(
            update={"decision_parameter_commitment": _decision_commitment(command)}
        )
    return command


def _candidate(command: DecideMemoryProposal) -> AuthContext:
    action = (
        "memory.reject"
        if command.decision == "reject"
        else "memory.edit_approve"
        if command.edited_content is not None
        else "memory.approve"
    )
    return _auth(
        action,
        proposal_id=command.proposal_id,
        parameter_commitment=command.decision_parameter_commitment or COMMITMENT,
    )


async def _operation_draft(repository: SqlMemoryRepository, operation: str):
    if operation == "create":
        return _draft(proposal_id=uuid4()), None
    target = await repository.create(_approved_memory())
    draft = _draft(proposal_id=uuid4(), operation=operation).model_copy(
        update={"target_memory_id": target.memory_id, "expected_version": target.version}
    )
    return draft, target


def _request_row(database: Any, proposal_id: UUID) -> tuple[object, ...]:
    with database.engine.connect() as tx:
        return tuple(
            tx.exec_driver_sql(
                "SELECT request_id,request_version,payload,key_id,mac "
                "FROM memory_approval_request_evidence WHERE request_id=?",
                (str(proposal_id),),
            ).one()
        )


def _request(database: Any, proposal_id: UUID) -> ApprovalRequestEvidence:
    request_id, version, payload, key_id, mac = _request_row(database, proposal_id)
    value = _signer().open_request(
        SealedApprovalEvidence(
            cast(bytes, payload),
            CommitmentValue("HMAC-SHA-256", cast(str, key_id), cast(str, mac)),
        )
    )
    assert value.key == ApprovalRequestKey(
        "memory", UUID(cast(str, request_id)), cast(int, version)
    )
    return value


def _event_rows(database: Any, proposal_id: UUID) -> tuple[tuple[object, ...], ...]:
    with database.engine.connect() as tx:
        return tuple(
            tuple(row)
            for row in tx.exec_driver_sql(
                "SELECT request_id,request_version,record_kind,payload,key_id,mac "
                "FROM memory_approval_event_evidence WHERE request_id=? ORDER BY record_kind",
                (str(proposal_id),),
            )
        )


def _decision(row: tuple[object, ...]) -> ApprovalDecisionEvidence:
    request_id, version, kind, payload, key_id, mac = row
    assert kind == "decision"
    value = _signer().open_decision(
        SealedApprovalEvidence(
            cast(bytes, payload),
            CommitmentValue("HMAC-SHA-256", cast(str, key_id), cast(str, mac)),
        )
    )
    assert value.key == ApprovalRequestKey(
        "memory", UUID(cast(str, request_id)), cast(int, version)
    )
    return value


_ROLLBACK_TABLES = (
    "memory_proposals",
    "memory_records",
    "memory_proposal_child_authorities",
    "memory_record_child_authorities",
    "memory_approval_request_evidence",
    "memory_approval_event_evidence",
    "authentication_challenges",
    "authentication_grants",
)


def _snapshot(database: Any) -> dict[str, tuple[tuple[object, ...], ...]]:
    with database.engine.connect() as tx:
        return {
            table: tuple(
                sorted(
                    (tuple(row) for row in tx.exec_driver_sql(f"SELECT * FROM {table}")),
                    key=repr,
                )
            )
            for table in _ROLLBACK_TABLES
        }


def _source_row(database: Any, proposal_id: UUID) -> tuple[object, ...]:
    with database.engine.connect() as tx:
        return tuple(
            tx.exec_driver_sql(
                "SELECT status,decided_at,decided_by_subject_id,decision_grant_id "
                "FROM memory_proposals WHERE proposal_id=?",
                (str(proposal_id),),
            ).one()
        )


@pytest.mark.asyncio
async def test_nonexistent_stored_grant_is_denied_before_direct_mutation(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError, match="auth_grant_required"):
            await service.decide(command, _candidate(command))

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_real_consumed_grant_records_direct_decision_without_action_row(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    authentication = _authentication(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        auth = await _consume(authentication, factory, _candidate(command), clock)
        clock.current += timedelta(seconds=1)
        await service.stage(draft, _context())
        clock.current += timedelta(seconds=1)

        result = await service.decide(command, auth)

        assert result.status == "approved"
        with memory_database.engine.connect() as tx:
            assert tx.exec_driver_sql("SELECT count(*) FROM action_proposals").scalar_one() == 0
        [row] = _event_rows(memory_database, draft.proposal_id)
        value = _decision(row)
        assert value.cause == "direct_memory_decision"
        assert value.actor_subject_id == SUBJECT_ID
        assert value.grant_id == auth.grant_id
        assert value.grant_consumed_at == auth.consumed_at < value.reviewed_at
        assert value.reviewed_at == clock.now()
        assert (
            value.decision_action_id,
            value.claim_id,
            value.receipt_id,
            value.enrollment_id,
        ) == (None, None, None, None)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_consumed_grant_remains_authoritative_after_original_expiry(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4(), expires_at=NOW + timedelta(minutes=5))
        command = _command(draft)
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        with memory_database.engine.connect() as tx:
            grant_expires_at = parse_utc_storage(
                cast(
                    str,
                    tx.exec_driver_sql(
                        "SELECT expires_at FROM authentication_grants WHERE id=?",
                        (str(auth.grant_id),),
                    ).scalar_one(),
                )
            )
        clock.current += timedelta(seconds=1)
        await service.stage(draft, _context())
        clock.current = NOW + timedelta(seconds=121)
        review_at = clock.now()

        result = await service.decide(command, auth)

        assert result.status == "approved"
        decision = _decision(_event_rows(memory_database, draft.proposal_id)[0])
        request = _request(memory_database, draft.proposal_id)
        assert decision.grant_id == auth.grant_id
        assert grant_expires_at < review_at < request.expires_at
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "operation,mode",
    (
        ("create", "reject"),
        ("create", "edit_approve"),
        ("replace", "approve"),
        ("delete", "approve"),
    ),
)
async def test_direct_transition_matrix_records_exact_signed_source_facts(
    memory_database, operation, mode
):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _service(factory, clock)
    try:
        draft, target = await _operation_draft(repository, operation)
        command = _command(draft, mode)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        clock.current += timedelta(seconds=1)

        result = await service.decide(command, auth)

        expected = "rejected" if mode == "reject" else "approved"
        assert result.status == expected
        request = _request(memory_database, draft.proposal_id)
        [row] = _event_rows(memory_database, draft.proposal_id)
        value = _decision(row)
        status, decided_at, decided_by, decision_grant = _source_row(
            memory_database, draft.proposal_id
        )
        assert value.request_commitment == _signer().seal_request(request).commitment
        assert value.key == request.key == ApprovalRequestKey("memory", draft.proposal_id, 1)
        assert value.decision == expected
        assert value.cause == "direct_memory_decision"
        assert value.actor_subject_id == request.target_subject_id == SUBJECT_ID
        assert value.reviewed_at == parse_utc_storage(cast(str, decided_at)) == clock.now()
        assert value.grant_consumed_at == auth.consumed_at
        assert value.grant_id == auth.grant_id
        assert status == expected
        assert decided_by == str(SUBJECT_ID)
        assert decision_grant == str(auth.grant_id)
        assert (
            value.decision_action_id,
            value.claim_id,
            value.receipt_id,
            value.enrollment_id,
        ) == (None, None, None, None)
        with memory_database.engine.connect() as tx:
            if mode == "reject":
                count = tx.exec_driver_sql(
                    "SELECT count(*) FROM memory_records WHERE approved_proposal_id=?",
                    (str(draft.proposal_id),),
                ).scalar_one()
                assert count == 0
            elif operation == "delete":
                assert target is not None
                deleted = tx.exec_driver_sql(
                    "SELECT deleted_proposal_id FROM memory_records WHERE memory_id=?",
                    (str(target.memory_id),),
                ).scalar_one()
                assert deleted == str(draft.proposal_id)
            elif operation == "replace":
                assert target is not None
                version = tx.exec_driver_sql(
                    "SELECT version FROM memory_records WHERE memory_id=?",
                    (str(target.memory_id),),
                ).scalar_one()
                assert version == 2
                assert value.key.version == 1
            else:
                content = tx.exec_driver_sql(
                    "SELECT content_json FROM memory_records WHERE approved_proposal_id=?",
                    (str(draft.proposal_id),),
                ).scalar_one()
                assert "mint" in content
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_stored_but_unconsumed_grant_is_denied(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        candidate = _candidate(command)
        await service.stage(draft, _context())
        grant = await _issue(
            cast(LocalAuthenticationService, service._authentication), candidate, clock
        )
        supplied = AuthContext(
            grant_id=grant.grant_id,
            subject_id=grant.subject_id,
            binding=grant.binding,
            assurance=grant.assurance,
            assurance_source=grant.assurance_source,
            consumed_at=clock.now(),
        )
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError, match="auth_grant_not_consumed"):
            await service.decide(command, supplied)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_stored_grant_binding_mismatch_is_denied(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        changed_binding = auth.binding.model_copy(update={"idempotency_key": uuid4()})
        supplied = auth.model_copy(update={"binding": changed_binding})
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError, match="auth_grant_binding_mismatch"):
            await service.decide(command, supplied)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ("generation", "revoked"))
async def test_current_subject_authority_is_rechecked(memory_database, change):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        with memory_database.engine.begin() as tx:
            if change == "generation":
                tx.exec_driver_sql(
                    "UPDATE subjects SET authority_generation=authority_generation+1 WHERE id=?",
                    (str(SUBJECT_ID),),
                )
            else:
                tx.exec_driver_sql(
                    "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
                    (utc_storage(clock.now()), str(SUBJECT_ID)),
                )
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError):
            await service.decide(command, auth)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("change", ("time", "assurance", "nested_binding"))
async def test_supplied_context_drift_is_denied_without_mutation(memory_database, change):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        if change == "time":
            supplied = auth.model_copy(
                update={"consumed_at": auth.consumed_at + timedelta(microseconds=1)}
            )
        elif change == "assurance":
            supplied = auth.model_copy(
                update={
                    "assurance": AssuranceLevel.PASSKEY_VERIFIED,
                    "assurance_source": "passkey",
                }
            )
        else:
            supplied = auth.model_copy(
                update={"binding": auth.binding.model_copy(update={"proposal_id": "forged"})}
            )
        before = _snapshot(memory_database)

        with pytest.raises((PermissionError, ValueError)):
            await service.decide(command, supplied)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_forged_command_model_copy_is_rejected_before_uow_mutation(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        forged = command.model_copy(update={"expected_version": True})
        before = _snapshot(memory_database)

        with pytest.raises((TypeError, ValueError)):
            await service.decide(forged, auth)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_malformed_real_verifier_return_is_rejected(memory_database, monkeypatch):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        original = service._authentication.require_consumed_context_in_uow

        async def malformed(*args, **kwargs):
            await original(*args, **kwargs)
            return object()

        monkeypatch.setattr(service._authentication, "require_consumed_context_in_uow", malformed)
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError, match="memory consumed grant mismatch"):
            await service.decide(command, auth)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_decide_uses_one_uow_and_never_reconsumes(memory_database, monkeypatch):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        verifier_uows = []
        run_uows = []
        original_require = service._authentication.require_consumed_context_in_uow
        original_run_sync = AsyncUnitOfWork.run_sync

        async def observe_require(uow, *args, **kwargs):
            verifier_uows.append(uow)
            return await original_require(uow, *args, **kwargs)

        async def reject_reconsume(*args, **kwargs):
            del args, kwargs
            raise AssertionError("decide must not consume a grant")

        async def observe_run_sync(self, operation):
            run_uows.append(self)
            return await original_run_sync(self, operation)

        monkeypatch.setattr(
            service._authentication, "require_consumed_context_in_uow", observe_require
        )
        monkeypatch.setattr(service._authentication, "consume_in_uow", reject_reconsume)
        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", observe_run_sync)

        result = await service.decide(command, auth)

        assert result.status == "approved"
        assert len(verifier_uows) == 1
        assert run_uows and all(uow is verifier_uows[0] for uow in run_uows)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_source_change_across_real_verifier_await_rolls_back(memory_database, monkeypatch):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        original = service._authentication.require_consumed_context_in_uow

        async def alter_source(uow, *args, **kwargs):
            exact = await original(uow, *args, **kwargs)

            def alter(tx):
                tx.exec_driver_sql(
                    "UPDATE memory_proposals SET reason='changed across await' WHERE proposal_id=?",
                    (str(draft.proposal_id),),
                )
                return True

            await uow.run_sync(alter)
            return exact

        monkeypatch.setattr(
            service._authentication, "require_consumed_context_in_uow", alter_source
        )
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError):
            await service.decide(command, auth)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_cancellation_at_real_verifier_await_exits_and_preserves_rows(
    memory_database, monkeypatch
):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    task = None
    waiter = None
    release = asyncio.Event()
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        original = service._authentication.require_consumed_context_in_uow
        reached = asyncio.Event()

        async def pause(uow, *args, **kwargs):
            exact = await original(uow, *args, **kwargs)
            reached.set()
            await release.wait()
            return exact

        monkeypatch.setattr(service._authentication, "require_consumed_context_in_uow", pause)
        before = _snapshot(memory_database)
        task = asyncio.create_task(service.decide(command, auth))
        waiter = asyncio.create_task(reached.wait())
        done, _ = await asyncio.wait(
            {task, waiter}, timeout=10, return_when=asyncio.FIRST_COMPLETED
        )
        if task in done:
            await task
            pytest.fail("decision returned before authentication verifier barrier")
        assert waiter in done, "authentication verifier did not reach cancellation barrier"
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        release.set()
        if task is not None and not task.done():
            task.cancel()
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)
        if waiter is not None and not waiter.done():
            waiter.cancel()
        if waiter is not None:
            await asyncio.gather(waiter, return_exceptions=True)
        await factory.aclose()

    assert _snapshot(memory_database) == before


@pytest.mark.asyncio
@pytest.mark.parametrize("offset_seconds", (0, 1))
async def test_equal_or_after_request_expiry_is_eventless(offset_seconds, memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        expires_at = NOW + timedelta(seconds=2)
        draft = _draft(proposal_id=uuid4(), expires_at=expires_at)
        command = _command(draft)
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        clock.current += timedelta(seconds=1)
        await service.stage(draft, _context())
        clock.current = expires_at + timedelta(seconds=offset_seconds)

        result = await service.decide(command, auth)

        assert result.status == "expired"
        assert _source_row(memory_database, draft.proposal_id)[0] == "expired"
        assert _event_rows(memory_database, draft.proposal_id) == ()
        with memory_database.engine.connect() as tx:
            assert (
                tx.exec_driver_sql(
                    "SELECT count(*) FROM memory_records WHERE approved_proposal_id=?",
                    (str(draft.proposal_id),),
                ).scalar_one()
                == 0
            )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("grant_state", ("missing", "unconsumed"))
async def test_expiry_does_not_admit_unauthenticated_grant(memory_database, grant_state):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4(), expires_at=NOW + timedelta(seconds=1))
        command = _command(draft)
        await service.stage(draft, _context())
        candidate = _candidate(command)
        if grant_state == "missing":
            supplied = candidate
        else:
            grant = await _issue(
                cast(LocalAuthenticationService, service._authentication), candidate, clock
            )
            supplied = AuthContext(
                grant_id=grant.grant_id,
                subject_id=grant.subject_id,
                binding=grant.binding,
                assurance=grant.assurance,
                assurance_source=grant.assurance_source,
                consumed_at=clock.now(),
            )
        clock.current += timedelta(seconds=2)
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError, match="auth_grant_(required|not_consumed)"):
            await service.decide(command, supplied)

        assert _snapshot(memory_database) == before
        assert _source_row(memory_database, draft.proposal_id)[0] == "pending"
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_review_before_request_creation_rolls_back_human_decision(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        clock.current += timedelta(seconds=2)
        await service.stage(draft, _context())
        clock.current -= timedelta(seconds=1)
        before = _snapshot(memory_database)

        with pytest.raises(PermissionError, match="memory approval review interval invalid"):
            await service.decide(command, auth)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("corruption", ("missing", "bad_mac", "closure"))
async def test_expiry_authenticates_format_one_request_and_empty_event_slots(
    memory_database, corruption
):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        expires_at = NOW + timedelta(seconds=2)
        draft = _draft(proposal_id=uuid4(), expires_at=expires_at)
        command = _command(draft)
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        await service.stage(draft, _context())
        with memory_database.engine.begin() as tx:
            if corruption == "missing":
                tx.exec_driver_sql(
                    "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                )
            elif corruption == "bad_mac":
                row = tuple(
                    tx.exec_driver_sql(
                        "SELECT request_id,request_version,payload,key_id,mac "
                        "FROM memory_approval_request_evidence WHERE request_id=?",
                        (str(draft.proposal_id),),
                    ).one()
                )
                tx.exec_driver_sql(
                    "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                )
                tx.exec_driver_sql(
                    "INSERT INTO memory_approval_request_evidence "
                    "(request_id,request_version,payload,key_id,mac) VALUES (?,?,?,?,?)",
                    (row[0], row[1], row[2], row[3], "A" * 43 + "="),
                )
            else:
                request = _request(memory_database, draft.proposal_id)
                sealed = _signer().seal_closure(
                    ApprovalClosureEvidence(
                        key=request.key,
                        household_id=request.household_id,
                        request_commitment=_signer().seal_request(request).commitment,
                        cause="subject_revoked",
                        actor_subject_id=None,
                        closed_at=request.created_at,
                    )
                )
                tx.exec_driver_sql(
                    "INSERT INTO memory_approval_event_evidence "
                    "(request_id,request_version,record_kind,payload,key_id,mac) "
                    "VALUES (?,1,'closure',?,?,?)",
                    (
                        str(draft.proposal_id),
                        sealed.payload,
                        sealed.commitment.key_id,
                        sealed.commitment.value_b64,
                    ),
                )
        clock.current = expires_at
        before = _snapshot(memory_database)
        before_events = _event_rows(memory_database, draft.proposal_id)

        with pytest.raises(ValueError):
            await service.decide(command, auth)

        assert _snapshot(memory_database) == before
        assert _event_rows(memory_database, draft.proposal_id) == before_events
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_canonical_legacy_request_decides_without_backfill(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        with memory_database.engine.begin() as tx:
            tx.exec_driver_sql(
                "UPDATE memory_proposals SET approval_evidence_format=0 WHERE proposal_id=?",
                (str(draft.proposal_id),),
            )
            tx.exec_driver_sql(
                "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                (str(draft.proposal_id),),
            )

        result = await service.decide(command, auth)

        assert result.status == "approved"
        assert _event_rows(memory_database, draft.proposal_id) == ()
        with memory_database.engine.connect() as tx:
            assert (
                tx.exec_driver_sql(
                    "SELECT count(*) FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                ).scalar_one()
                == 0
            )
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "corruption", ("missing", "bad_mac", "other_request", "source_drift", "closure")
)
async def test_format_one_evidence_corruption_rolls_back(memory_database, corruption):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        other = None
        sealed_closure = None
        if corruption == "other_request":
            other = _draft(proposal_id=uuid4())
            await service.stage(other, _context())
        elif corruption == "closure":
            request = _request(memory_database, draft.proposal_id)
            sealed_closure = _signer().seal_closure(
                ApprovalClosureEvidence(
                    key=request.key,
                    household_id=request.household_id,
                    request_commitment=_signer().seal_request(request).commitment,
                    cause="subject_revoked",
                    actor_subject_id=None,
                    closed_at=request.created_at,
                )
            )
        with memory_database.engine.begin() as tx:
            if corruption == "missing":
                tx.exec_driver_sql(
                    "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                )
            elif corruption == "bad_mac":
                row = tuple(
                    tx.exec_driver_sql(
                        "SELECT request_id,request_version,payload,key_id,mac "
                        "FROM memory_approval_request_evidence WHERE request_id=?",
                        (str(draft.proposal_id),),
                    ).one()
                )
                tx.exec_driver_sql(
                    "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                )
                tx.exec_driver_sql(
                    "INSERT INTO memory_approval_request_evidence "
                    "(request_id,request_version,payload,key_id,mac) VALUES (?,?,?,?,?)",
                    (row[0], row[1], row[2], row[3], "A" * 43 + "="),
                )
            elif corruption == "source_drift":
                tx.exec_driver_sql(
                    "UPDATE memory_proposals SET sensitivity='public' WHERE proposal_id=?",
                    (str(draft.proposal_id),),
                )
            elif corruption == "other_request":
                assert other is not None
                other_row = tuple(
                    tx.exec_driver_sql(
                        "SELECT payload,key_id,mac FROM memory_approval_request_evidence "
                        "WHERE request_id=?",
                        (str(other.proposal_id),),
                    ).one()
                )
                tx.exec_driver_sql(
                    "DELETE FROM memory_approval_request_evidence WHERE request_id=?",
                    (str(draft.proposal_id),),
                )
                tx.exec_driver_sql(
                    "INSERT INTO memory_approval_request_evidence "
                    "(request_id,request_version,payload,key_id,mac) VALUES (?,1,?,?,?)",
                    (str(draft.proposal_id), *other_row),
                )
            else:
                assert sealed_closure is not None
                tx.exec_driver_sql(
                    "INSERT INTO memory_approval_event_evidence "
                    "(request_id,request_version,record_kind,payload,key_id,mac) "
                    "VALUES (?,1,'closure',?,?,?)",
                    (
                        str(draft.proposal_id),
                        sealed_closure.payload,
                        sealed_closure.commitment.key_id,
                        sealed_closure.commitment.value_b64,
                    ),
                )
        before = _snapshot(memory_database)

        with pytest.raises((PermissionError, ValueError)):
            await service.decide(command, auth)

        assert _snapshot(memory_database) == before
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize(
    "operation,mode",
    (("create", "approve"), ("create", "reject"), ("replace", "approve"), ("delete", "approve")),
)
async def test_event_insert_failure_observes_real_writes_then_rolls_back(
    memory_database, operation, mode
):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    repository = SqlMemoryRepository(factory, clock)
    service = _service(factory, clock)
    try:
        draft, target = await _operation_draft(repository, operation)
        command = _command(draft, mode)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        before = _snapshot(memory_database)
        failure = RuntimeError("direct memory event insert fault")
        observations = []

        def inject(connection, cursor, statement, parameters, context, executemany):
            del cursor, parameters, context, executemany
            if (
                not statement.lower()
                .strip()
                .startswith("insert into memory_approval_event_evidence")
            ):
                return
            status = connection.exec_driver_sql(
                "SELECT status FROM memory_proposals WHERE proposal_id=?",
                (str(draft.proposal_id),),
            ).scalar_one()
            approved = connection.exec_driver_sql(
                "SELECT count(*) FROM memory_records WHERE approved_proposal_id=?",
                (str(draft.proposal_id),),
            ).scalar_one()
            deleted = connection.exec_driver_sql(
                "SELECT count(*) FROM memory_records WHERE deleted_proposal_id=?",
                (str(draft.proposal_id),),
            ).scalar_one()
            expected_status = "rejected" if mode == "reject" else "approved"
            assert status == expected_status
            if mode == "reject":
                assert approved == deleted == 0
            elif operation == "delete":
                assert target is not None and deleted == 1
            else:
                assert approved == 1 and deleted == 0
            observations.append((status, approved, deleted))
            raise failure

        event.listen(memory_database.engine, "before_cursor_execute", inject)
        try:
            with pytest.raises(RuntimeError) as caught:
                await service.decide(command, auth)
            assert caught.value is failure
        finally:
            event.remove(memory_database.engine, "before_cursor_execute", inject)

        assert len(observations) == 1
        assert _snapshot(memory_database) == before
        with memory_database.engine.connect() as tx:
            consumed = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(auth.grant_id),),
            ).scalar_one()
        assert consumed == utc_storage(auth.consumed_at)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_task_cancellation_after_real_event_rolls_back_every_write(
    memory_database, monkeypatch
):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    task = None
    waiter = None
    release = asyncio.Event()
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        before = _snapshot(memory_database)
        reached = asyncio.Event()
        original_run_sync = AsyncUnitOfWork.run_sync

        async def gated_run_sync(self, operation):
            result = await original_run_sync(self, operation)
            if getattr(operation, "__name__", "") == "persist":
                observed = await original_run_sync(
                    self,
                    lambda tx: (
                        tx.exec_driver_sql(
                            "SELECT count(*) FROM memory_approval_event_evidence "
                            "WHERE request_id=?",
                            (str(draft.proposal_id),),
                        ).scalar_one(),
                        tx.exec_driver_sql(
                            "SELECT status FROM memory_proposals WHERE proposal_id=?",
                            (str(draft.proposal_id),),
                        ).scalar_one(),
                        tx.exec_driver_sql(
                            "SELECT count(*) FROM memory_records WHERE approved_proposal_id=?",
                            (str(draft.proposal_id),),
                        ).scalar_one(),
                    ),
                )
                assert observed == (1, "approved", 1)
                reached.set()
                await release.wait()
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "run_sync", gated_run_sync)
        task = asyncio.create_task(service.decide(command, auth))
        waiter = asyncio.create_task(reached.wait())
        done, _ = await asyncio.wait(
            {task, waiter}, timeout=10, return_when=asyncio.FIRST_COMPLETED
        )
        if task in done:
            await task
            pytest.fail("decision returned before direct-event cancellation barrier")
        assert waiter in done, "real direct event did not reach cancellation barrier"
        task.cancel()
        with pytest.raises(asyncio.CancelledError):
            await task
    finally:
        release.set()
        if task is not None and not task.done():
            task.cancel()
        if task is not None:
            await asyncio.gather(task, return_exceptions=True)
        if waiter is not None and not waiter.done():
            waiter.cancel()
        if waiter is not None:
            await asyncio.gather(waiter, return_exceptions=True)
        await factory.aclose()

    assert _snapshot(memory_database) == before


@pytest.mark.asyncio
async def test_terminal_public_retry_cannot_overwrite_first_signed_bytes(memory_database):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        candidate = _candidate(command)
        await service.stage(draft, _context())
        original_auth = await _consume_for_service(service, factory, candidate, clock)
        await service.decide(command, original_auth)
        original_rows = _event_rows(memory_database, draft.proposal_id)
        original_source = _source_row(memory_database, draft.proposal_id)
        retry_auth = await _consume_for_service(service, factory, candidate, clock)

        with pytest.raises(PermissionError, match="memory decision authorization denied"):
            await service.decide(command, retry_auth)

        assert retry_auth.grant_id != original_auth.grant_id
        assert _event_rows(memory_database, draft.proposal_id) == original_rows
        assert _source_row(memory_database, draft.proposal_id) == original_source
        with memory_database.engine.connect() as tx:
            consumed = tx.exec_driver_sql(
                "SELECT consumed_at FROM authentication_grants WHERE id=?",
                (str(retry_auth.grant_id),),
            ).scalar_one()
        assert consumed == utc_storage(retry_auth.consumed_at)
    finally:
        await factory.aclose()


@pytest.mark.asyncio
async def test_repository_semantic_replay_is_idempotent_and_conflicts_preserve_first(
    memory_database, monkeypatch
):
    clock = _Clock()
    factory = _uow_factory(memory_database)
    service = _service(factory, clock)
    signer = _signer()
    writer = DirectMemoryApprovalHistory(
        evidence=ApprovalEvidenceRepository(commitments=signer), commitments=signer
    )
    try:
        draft = _draft(proposal_id=uuid4())
        command = _command(draft)
        await service.stage(draft, _context())
        auth = await _consume_for_service(service, factory, _candidate(command), clock)
        await service.decide(command, auth)
        original = _event_rows(memory_database, draft.proposal_id)
        value = _decision(original[0])
        facts = dict(
            key=value.key,
            household_id=value.household_id,
            decision=value.decision,
            actor_subject_id=value.actor_subject_id,
            reviewed_at=value.reviewed_at,
            grant_consumed_at=value.grant_consumed_at,
            grant_id=value.grant_id,
        )

        async def write(**changes):
            supplied = facts | changes
            async with factory() as uow:
                await uow.run_sync(
                    lambda tx: writer.record_direct_memory_decision_in_tx(tx, **supplied)
                )
                await uow.commit()

        await write()
        assert _event_rows(memory_database, draft.proposal_id) == original
        for changes in (
            {"grant_id": uuid4()},
            {"reviewed_at": value.reviewed_at + timedelta(microseconds=1)},
            {"decision": "rejected"},
        ):
            with pytest.raises((PermissionError, ValueError)):
                await write(**changes)
            assert _event_rows(memory_database, draft.proposal_id) == original

        observed = []
        original_put = writer._evidence.put_decision_in_tx

        def observe_put(tx, supplied):
            observed.append(supplied)
            return original_put(tx, supplied)

        monkeypatch.setattr(writer._evidence, "put_decision_in_tx", observe_put)
        earlier_consumed_at = value.grant_consumed_at - timedelta(microseconds=1)
        with pytest.raises((PermissionError, ValueError)):
            await write(grant_consumed_at=earlier_consumed_at)
        assert len(observed) == 1
        assert observed[0].grant_consumed_at == earlier_consumed_at <= value.reviewed_at
        assert _event_rows(memory_database, draft.proposal_id) == original
    finally:
        await factory.aclose()


@pytest.mark.asyncio
@pytest.mark.parametrize("lockout_case", ["guest_identity_services_only_inputs"], indirect=True)
async def test_production_composition_shares_real_authentication_and_history_graph(lockout_case):
    case = lockout_case

    async def exercise():
        production = await _accepted_action_memory_production(case)
        memory = production.runtime.memory_proposals
        assert type(memory._authentication) is LocalAuthenticationService
        assert memory._authentication is production.identity.identity_services.authentication
        assert type(memory._direct_history) is DirectMemoryApprovalHistory
        assert memory._direct_history._evidence is memory._approval_evidence
        assert memory._direct_history._commitments is memory._approval_commitments
        assert memory._child_decisions is not None
        assert memory._child_decisions._history._evidence is memory._approval_evidence
        assert memory._child_decisions._history._commitments is memory._approval_commitments

    await lockout_support._canonical_await(case.factory, exercise())
    require_owner_observation(case.custody)
