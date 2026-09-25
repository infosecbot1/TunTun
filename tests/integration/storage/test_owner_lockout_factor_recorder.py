from __future__ import annotations

import asyncio
from dataclasses import replace
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease
from tuntun_core.services.auth.recovery import RecoveryService

from tests.fixtures.owner_lockout_custody import owner_custody_for, owner_original
from tests.integration.storage.test_owner_recovery_runtime import RECOVERY_CODE
from tests.owner_lockout_support import _canonical_await

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = [
    pytest.mark.asyncio,
    pytest.mark.parametrize("lockout_case", ["factor_inputs"], indirect=True),
]


async def _consume(case):
    return await _canonical_await(
        case.factory,
        case.services.recovery.consume(
            case.pin_grant.grant_id,
            RECOVERY_CODE,
            case.presence,
            case.run.binding,
            owner_lockout_run_id=case.run.run_id,
        ),
    )


async def _read_run(case):
    async def read():
        async with owner_original(case.factory) as original:
            run = await original.owner_lockout.load_in_uow(case.run.run_id)
            await original.rollback()
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete and original.terminal_release_complete
        return run

    return await _canonical_await(case.factory, read())


async def test_real_factor_producer_records_its_run_transition(lockout_case, monkeypatch):
    case = lockout_case
    real_append = case.services.recovery._audit.append
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    events, originals = {}, []

    async def append(uow, draft, **kwargs):
        result = await real_append(uow, draft, **kwargs)
        if draft.action_code in {"auth.recovery.code_consumed", "auth.recovery.grant_issued"}:
            events[draft.action_code] = (uow, draft.event_id)
        return result

    async def record(repository, run, **kwargs):
        for action, field in (
            ("auth.recovery.code_consumed", "code_consumed_audit_event_id"),
            ("auth.recovery.grant_issued", "grant_issued_audit_event_id"),
        ):
            assert events[action] == (repository._uow, kwargs[field])
        result = await real_record(repository, run, **kwargs)
        assert await repository.load_in_uow(run.run_id) == result
        originals.append(repository._uow)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.services.recovery._audit, "append", append)
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        grant = await _consume(case)
    assert len(originals) == 1
    assert originals[0].transaction_outcome.state == "committed"
    assert originals[0].transaction_outcome.exit_complete
    assert originals[0].terminal_release_complete
    run = await _read_run(case)
    assert run.state == "factors_consumed"
    assert run.revision == 3
    assert run.reservation == case.run.reservation
    assert run.candidate == case.run.candidate
    assert run.binding == case.run.binding
    assert run.factors.pin_grant_id == str(case.pin_grant.grant_id)
    assert run.factors.presence_receipt_id == str(case.presence.receipt_id)
    assert run.factors.recovery_grant_id == str(grant.grant_id)


async def test_dedicated_factors_without_run_scope_do_not_consume(lockout_case):
    case = lockout_case
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_factor_scope_required$"):
        await _canonical_await(
            case.factory,
            case.services.recovery.consume(
                case.pin_grant.grant_id, RECOVERY_CODE, case.presence, case.run.binding
            ),
        )
    assert await case.snapshot() == before


async def test_repeated_factor_producer_keeps_first_committed_evidence(lockout_case):
    case = lockout_case
    await _consume(case)
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_factor_target_required$"):
        await _consume(case)
    assert await case.snapshot() == before


async def test_factor_target_requires_the_complete_binding(lockout_case):
    case = lockout_case
    before = await case.snapshot()
    binding = case.run.binding.model_copy(update={"turn_id": uuid4()})
    with pytest.raises(PermissionError, match="^owner_lockout_factor_binding_mismatch$"):
        await _canonical_await(
            case.factory,
            case.services.recovery.consume(
                case.pin_grant.grant_id,
                RECOVERY_CODE,
                case.presence,
                binding,
                owner_lockout_run_id=case.run.run_id,
            ),
        )
    assert await case.snapshot() == before


async def test_run_id_without_composed_authority_does_not_consume(lockout_case):
    case = lockout_case
    configured = case.services.recovery
    unscoped = RecoveryService(
        case.factory,
        case.clock,
        case.services.authentication,
        case.services.local_presence,
        configured._audit,
        audit_root=configured._audit_root,
        audit_key_id=configured._audit_key_id,
    )
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_factor_scope_required$"):
        await _canonical_await(
            case.factory,
            unscoped.consume(
                case.pin_grant.grant_id,
                RECOVERY_CODE,
                case.presence,
                case.run.binding,
                owner_lockout_run_id=case.run.run_id,
            ),
        )
    assert await case.snapshot() == before


@pytest.mark.parametrize("boundary", ["swapped_audits", "after_cas", "after_audit"])
async def test_factor_recording_failure_rolls_back_all_genuine_effects(
    lockout_case, monkeypatch, boundary
):
    case = lockout_case
    before = await case.snapshot()
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    real_append = case.services.recovery._audit.append
    reached = []

    async def record(repository, run, **kwargs):
        if boundary == "swapped_audits":
            reached.append(boundary)
            kwargs["code_consumed_audit_event_id"], kwargs["grant_issued_audit_event_id"] = (
                kwargs["grant_issued_audit_event_id"],
                kwargs["code_consumed_audit_event_id"],
            )
        result = await real_record(repository, run, **kwargs)
        if boundary == "after_cas":
            reached.append(boundary)
            raise RuntimeError("synthetic_after_factor_cas")
        return result

    async def append(uow, draft, **kwargs):
        result = await real_append(uow, draft, **kwargs)
        if boundary == "after_audit" and draft.action_code == "auth.recovery.grant_issued":
            reached.append(boundary)
            raise RuntimeError("synthetic_after_factor_audit")
        return result

    denial = (
        "owner_lockout_audit_link_mismatch"
        if boundary == "swapped_audits"
        else "synthetic_after_factor_cas"
        if boundary == "after_cas"
        else "synthetic_after_factor_audit"
    )
    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        patch.setattr(case.services.recovery._audit, "append", append)
        with pytest.raises((PermissionError, RuntimeError), match=f"^{denial}$"):
            await _consume(case)
    assert reached == [boundary]
    assert await case.snapshot() == before


@pytest.mark.parametrize(
    ("seconds", "denial"),
    [(61, "local_presence_receipt_expired"), (-1, "recovery_transaction_clock_regressed")],
)
async def test_final_freshness_is_checked_after_actual_run_cas(
    lockout_case, monkeypatch, seconds, denial
):
    case = lockout_case
    before = await case.snapshot()
    real_record, real_now = SqlOwnerLockoutRepository.record_factors_in_uow, case.clock.now
    offset, reached = timedelta(), []

    async def record(repository, run, **kwargs):
        nonlocal offset
        result = await real_record(repository, run, **kwargs)
        reached.append(result.revision)
        offset = timedelta(seconds=seconds)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        with pytest.raises(PermissionError, match=f"^{denial}$"):
            await _consume(case)
    assert reached == [3]
    assert await case.snapshot() == before


async def test_cancellation_after_run_cas_closes_the_actual_original(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    originals = []

    async def record(repository, run, **kwargs):
        await real_record(repository, run, **kwargs)
        originals.append(repository._uow)
        asyncio.current_task().cancel()
        await asyncio.Event().wait()

    with monkeypatch.context() as patch:
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        with pytest.raises(asyncio.CancelledError):
            await _consume(case)
    assert len(originals) == 1
    assert originals[0].transaction_outcome.state == "rolled_back"
    assert originals[0].transaction_outcome.exit_complete
    assert originals[0].terminal_release_complete
    assert await case.snapshot() == before


@pytest.mark.parametrize("audit_failure", ["none", "error", "cancel"])
async def test_real_presence_denial_retains_lease_owned_audit_original(
    lockout_case, monkeypatch, audit_failure
):
    case = lockout_case
    before = dict(await case.snapshot())
    invalid = replace(
        case.presence,
        signature=bytes([case.presence.signature[0] ^ 1]) + case.presence.signature[1:],
    )
    real_bind = _ClosedEnrollmentLease.bind_original
    real_append = case.services.local_presence._append_verification_denial_in_uow
    bound, audited = [], []

    def bind(lease, original):
        real_bind(lease, original)
        bound.append((lease, original))

    async def append(original, receipt, binding, reason):
        assert bound[-1][1] is original
        assert bound[-1][0]._original is original
        await real_append(original, receipt, binding, reason)
        audited.append(original)
        if audit_failure == "error":
            raise RuntimeError("synthetic_presence_denial_audit")
        if audit_failure == "cancel":
            asyncio.current_task().cancel()
            await asyncio.Event().wait()

    with monkeypatch.context() as patch:
        patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
        patch.setattr(case.services.local_presence, "_append_verification_denial_in_uow", append)
        with pytest.raises(PermissionError) as denied:
            await _canonical_await(
                case.factory,
                case.services.recovery.consume(
                    case.pin_grant.grant_id,
                    RECOVERY_CODE,
                    invalid,
                    case.run.binding,
                    owner_lockout_run_id=case.run.run_id,
                ),
            )
    assert str(denied.value) == "local_presence_signature_invalid"
    assert len(bound) == 2 and bound[0][0] is bound[1][0]
    assert audited == [bound[1][1]]
    assert all(original.terminal_release_complete for _, original in bound)
    assert all(original.transaction_outcome.exit_complete for _, original in bound)
    assert bound[0][1].transaction_outcome.state == "rolled_back"
    assert audited[0].transaction_outcome.state == (
        "committed" if audit_failure == "none" else "rolled_back"
    )
    after = dict(await case.snapshot())
    if audit_failure == "none":
        assert len(after["audit_receipts"]) == len(before["audit_receipts"]) + 1
        after.pop("audit_receipts")
        before.pop("audit_receipts")
    elif audit_failure == "cancel":
        assert isinstance(denied.value.__cause__, asyncio.CancelledError)
    else:
        assert isinstance(denied.value.__cause__, RuntimeError)
    assert after == before


async def test_factor_recorder_rejects_new_authority_created_after_kdf(lockout_case, monkeypatch):
    case = lockout_case
    real_verify = case.services.recovery._verify_recovery_code
    observed = []

    async def verify(candidates, code):
        result = await real_verify(candidates, code)
        binding = case.run.binding.model_copy(
            update={
                "action_name": "access.change",
                "proposal_id": uuid4(),
                "turn_id": uuid4(),
                "session_id": uuid4(),
                "idempotency_key": uuid4(),
            }
        )
        await case.services.authentication.start(
            AuthenticationRequest(
                subject_id=binding.subject_id,
                binding=binding,
                requested_assurance=AssuranceLevel.PIN_VERIFIED,
            )
        )
        observed.append(await case.snapshot())
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.services.recovery, "_verify_recovery_code", verify)
        with pytest.raises(PermissionError, match="^owner_lockout_prior_authority_changed$"):
            await _consume(case)
    assert len(observed) == 1
    assert await case.snapshot() == observed[0]


async def test_final_clock_cannot_predate_recorded_update(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    real_append, real_record = (
        case.services.recovery._audit.append,
        SqlOwnerLockoutRepository.record_factors_in_uow,
    )
    real_now = case.clock.now
    offset, recorded = timedelta(), []

    async def append(uow, draft, **kwargs):
        result = await real_append(uow, draft, **kwargs)
        if draft.action_code == "auth.recovery.grant_issued":
            case.clock.advance(timedelta(microseconds=1))
        return result

    async def record(repository, run, **kwargs):
        nonlocal offset
        result = await real_record(repository, run, **kwargs)
        assert kwargs["now"] > kwargs["consumed_at"]
        recorded.append(result.updated_at)
        offset = -timedelta(microseconds=1)
        return result

    with monkeypatch.context() as patch:
        patch.setattr(case.clock, "now", lambda: real_now() + offset)
        patch.setattr(case.services.recovery._audit, "append", append)
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        with pytest.raises(PermissionError, match="^recovery_transaction_clock_regressed$"):
            await _consume(case)
    assert len(recorded) == 1
    assert await case.snapshot() == before


async def test_lost_factor_commit_reply_preserves_original_and_does_not_retry(
    lockout_case, monkeypatch
):
    case = lockout_case
    custody = owner_custody_for(case.factory)
    real_record = SqlOwnerLockoutRepository.record_factors_in_uow
    real_commit = UnitOfWork.commit
    real_bind = _ClosedEnrollmentLease.bind_original
    originals, bound, committed = [], [], []
    primary = RuntimeError("synthetic_factor_commit_reply_lost")

    def bind(lease, original):
        real_bind(lease, original)
        bound.append((lease, original))

    async def record(repository, run, **kwargs):
        result = await real_record(repository, run, **kwargs)
        originals.append(repository._uow)
        return result

    def commit(tx):
        real_commit(tx)
        if originals and tx is originals[0]._sync:
            committed.append(tx.transaction_outcome.state)
            raise primary

    with monkeypatch.context() as patch:
        patch.setattr(_ClosedEnrollmentLease, "bind_original", bind)
        patch.setattr(SqlOwnerLockoutRepository, "record_factors_in_uow", record)
        patch.setattr(UnitOfWork, "commit", commit)
        allocated_before = len(custody["originals"])
        with pytest.raises(RuntimeError) as caught:
            await _consume(case)
    allocated = custody["originals"][allocated_before:]
    assert caught.value is primary
    assert committed == ["committed"]
    assert len(originals) == 1
    assert len(bound) == 2 and bound[0][0] is bound[1][0]
    assert len(allocated) == 2
    assert all(allocated[index][0] is bound[index][1] for index in range(2))
    assert bound[1][1] is originals[0]
    assert all(original.terminal_release_complete for _, original in bound)
    assert all(original.transaction_outcome.exit_complete for _, original in bound)
    assert originals[0].transaction_outcome.state == "committed"
    run = await _read_run(case)
    assert run.state == "factors_consumed" and run.revision == 3
    before_retry = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_factor_target_required$"):
        await _consume(case)
    assert await case.snapshot() == before_retry
