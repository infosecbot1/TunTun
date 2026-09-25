from __future__ import annotations

import asyncio
import hashlib
from contextlib import suppress
from dataclasses import replace
from uuid import UUID, uuid4

import pytest
from tuntun_contracts.policy import AssuranceLevel, AuthenticationRequest, AuthenticationResponse
from tuntun_core.adapters.sqlcipher import owner_lockout_repositories as lockout_sql
from tuntun_core.adapters.sqlcipher.owner_auth_repositories import SqlWebAuthnCredentialRepository
from tuntun_core.adapters.sqlcipher.owner_lockout_repositories import SqlOwnerLockoutRepository
from tuntun_core.services.actions.executor import PreparedExternalExecution
from tuntun_core.services.audit.ledger import AsyncAuditLedger
from tuntun_core.services.auth.dpop import LoopbackDpopVerifier
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_records import OwnerLockoutRun
from tuntun_core.services.auth.owner_passkeys import (
    _consume_credential_step_up_grant,
    _require_credential_step_up_grant,
)
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.owner_lockout_custody import (
    owner_custody_for,
    owner_original,
    require_owner_observation,
)
from tests.integration.search.test_search_status_budget_writes import _snapshot_in_uow
from tests.integration.storage.test_owner_recovery_runtime import HOUSEHOLD_ID, OWNER_ID, PIN
from tests.owner_lockout_support import (
    _canonical_await,
    _canonical_snapshot,
    _canonical_sql,
    _old_child_write,
    _preservation_rows_in_tx,
    _sealed_run,
    _settle_worker,
    _tracked_worker,
)

pytest_plugins = ("tests.owner_lockout_support",)
pytestmark = pytest.mark.asyncio


async def _finish(case):
    return await asyncio.wait_for(case.committer.finish(case.run_id, case.proof), timeout=10)


async def _retained_factors(case):
    async with owner_original(case.factory) as original:
        return await original.run_sync(
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT * FROM auth_credentials WHERE id IN (?,?,?) ORDER BY id",
                    tuple(str(value) for value in (case.pin_id, case.code_id, case.unused_code_id)),
                ).fetchall()
            )
        )


async def test_internal_finish_retires_actual_old_authority_and_preserves_owner_factors(
    lockout_case,
):
    case = lockout_case
    before = dict(await case.snapshot())
    retained = await _retained_factors(case)
    assert len(retained) == 3
    result = await _finish(case)
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert await case.canonical_counts() == (1, 1, 2)
    after = dict(await case.snapshot())
    for table in ("households", "subjects", "current_owner_authority", "installation_ownership"):
        assert after[table] == before[table]
    assert await _retained_factors(case) == retained
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await original.admin_sessions.require_principal_in_uow(
                case.legacy_principals[0], case.clock.now()
            )
        with pytest.raises(PermissionError, match="^lan_session_authority_required$"):
            await original.lan_admin_sessions.require_current_in_uow(
                case.legacy_principals[2].admin_session_id,
                origin_generation=1,
                now=case.clock.now(),
            )
        sessions = await original.run_sync(
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    (
                        "SELECT auth_grant_id,session_version,revoked_at FROM admin_sessions "
                        "ORDER BY id"
                    ),
                ).fetchall()
            )
        )
        assert sessions == ((None, 2, utc_storage(case.clock.now())),) * 3
        proof = await original.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    (
                        "SELECT token_sha256,current_nonce_sha256,revoked_at FROM "
                        "loopback_session_proofs"
                    ),
                ).one()
            )
        )
        assert proof == (b"t" * 32, b"n" * 32, utc_storage(case.clock.now()))
        old_rows = await original.run_sync(
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT id,credential_id_sha256,credential_version,revoked_at FROM "
                    "webauthn_credentials "
                    "WHERE id IN (?,?) ORDER BY id",
                    tuple(str(value) for value in case.old_ids),
                ).fetchall()
            )
        )
        assert len(old_rows) == 2
        for _, digest, version, retired_at in old_rows:
            assert version == 2 and retired_at == utc_storage(case.clock.now())
            with pytest.raises(PermissionError, match="^webauthn_credential_not_active$"):
                await original.webauthn_credentials.find_active_by_credential_id_hash_in_uow(
                    digest, now=case.clock.now()
                )
        for grant in (case.run.factors.pin_grant_id, case.run.factors.recovery_grant_id):
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                await case.services.authentication.require_consumed_context_in_uow(
                    original, UUID(grant), case.run.binding
                )
        with pytest.raises(PermissionError, match="^webauthn_challenge_not_open$"):
            await original.webauthn_challenges.find_open_by_challenge_hash_in_uow(
                "owner_recovery",
                bytes.fromhex(case.run.candidate.registration_challenge_sha256),
                now=case.clock.now(),
            )
        await original.rollback()
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


async def test_old_local_surfaces_deny_and_preserve_original_terminal_history(lockout_case):
    case, old = lockout_case, lockout_case.old_local
    assert old.created_at < utc_storage(case.clock.now())
    await _finish(case)
    before = await case.snapshot()
    # These are the actual service entry points. The open PIN challenge had a
    # valid retained credential; denial must come from its retired challenge.
    with pytest.raises(PermissionError, match="^authentication_challenge_not_open$"):
        await case.services.authentication.verify(
            AuthenticationResponse(
                challenge_id=old.open_pin.challenge_id,
                response=PIN,
                occurred_at=case.clock.now(),
            )
        )
    with pytest.raises(PermissionError, match="^local_credential_required$"):
        await case.services.authentication.start(
            AuthenticationRequest(
                subject_id=OWNER_ID,
                binding=old.open_passkey.binding,
                requested_assurance=AssuranceLevel.PASSKEY_VERIFIED,
            )
        )
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.consume_in_uow(
                original, old.unused_pin.grant_id, old.unused_pin.binding
            )
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(
                original, old.consumed_pin.grant_id, old.consumed_pin.binding
            )
        with pytest.raises(PermissionError, match="^local_presence_receipt_consumed$"):
            await case.services.local_presence.consume_verified_in_uow(original, old.presence)

        def history(tx):
            open_rows = tuple(
                tuple(
                    tx.exec_driver_sql(
                        "SELECT state,verified_at FROM authentication_challenges WHERE id=?",
                        (str(challenge.challenge_id),),
                    ).one()
                )
                for challenge in (old.open_pin, old.open_passkey)
            )
            terminal = tuple(
                tuple(
                    tx.exec_driver_sql(
                        "SELECT c.state,c.verified_at,g.consumed_at,g.revoked_at FROM "
                        "authentication_grants g "
                        "JOIN authentication_challenges c ON c.id=g.challenge_id WHERE g.id=?",
                        (str(grant.grant_id),),
                    ).one()
                )
                for grant in (old.unused_pin, old.consumed_pin)
            )
            passkey = tuple(
                tx.exec_driver_sql(
                    "SELECT active,version,revoked_at FROM auth_credentials WHERE id=?",
                    (str(old.passkey_id),),
                ).one()
            )
            presence = tx.exec_driver_sql(
                "SELECT consumed_at FROM local_presence_receipts WHERE id=?",
                (str(old.presence.receipt_id),),
            ).scalar_one()
            return open_rows, terminal, passkey, presence

        open_rows, terminal, passkey, presence = await original.run_sync(history)
        retired_at = utc_storage(case.clock.now())
        assert open_rows == (("denied", retired_at),) * 2
        assert terminal == (
            ("verified", old.created_at, None, retired_at),
            ("verified", old.created_at, old.created_at, retired_at),
        )
        assert passkey == (0, 1, retired_at)
        assert presence == retired_at
        await original.rollback()
    assert await case.snapshot() == before


@pytest.mark.parametrize("boundary", ["retirement", "credential", "epoch", "audit"])
async def test_internal_finish_failure_rolls_back_every_replacement_effect(
    lockout_case, monkeypatch, boundary
):
    case = lockout_case
    before = await case.snapshot()
    primary = RuntimeError(f"synthetic_failure_after_{boundary}")
    if boundary == "retirement":
        target, name = SqlOwnerLockoutRepository, "retire_prior_owner_authority_in_uow"
    elif boundary == "credential":
        target, name = SqlWebAuthnCredentialRepository, "insert_in_uow"
    elif boundary == "epoch":
        target, name = SqlOwnerLockoutRepository, "advance_recovery_generation_in_uow"
    else:
        target, name = AsyncAuditLedger, "append"
    real = getattr(target, name)

    async def fail_after_actual_effect(instance, *args, **kwargs):
        await real(instance, *args, **kwargs)
        raise primary

    with monkeypatch.context() as injection:
        injection.setattr(target, name, fail_after_actual_effect)
        with pytest.raises(RuntimeError) as caught:
            await _finish(case)
        assert caught.value is primary
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    # Same original run/code-consumption record remains usable; the final grant's
    # attempted consume was rolled back, no new reservation or code is created.
    result = await _finish(case)
    assert result.state == "replacement_committed"
    assert await case.canonical_counts() == (1, 1, 2)


async def test_deadline_crossing_after_real_grant_consume_rolls_back(lockout_case, monkeypatch):
    case = lockout_case
    before = await case.snapshot()
    consume = LocalAuthenticationService.consume_in_uow

    async def consume_then_cross_deadline(service, original, grant_id, binding):
        result = await consume(service, original, grant_id, binding)
        if grant_id == case.run.recovery_grant_id:
            case.clock.advance(121)
        return result

    with monkeypatch.context() as injection:
        injection.setattr(LocalAuthenticationService, "consume_in_uow", consume_then_cross_deadline)
        with pytest.raises(PermissionError, match="^owner_lockout_original_deadline_elapsed$"):
            await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0


async def test_later_grant_consumption_time_is_not_predated_by_retirement(
    lockout_case, monkeypatch
):
    case = lockout_case
    consume = LocalAuthenticationService.consume_in_uow

    async def advance_then_consume(service, original, grant_id, binding):
        if grant_id == case.run.recovery_grant_id:
            case.clock.advance(1)
        return await consume(service, original, grant_id, binding)

    with monkeypatch.context() as injection:
        injection.setattr(LocalAuthenticationService, "consume_in_uow", advance_then_consume)
        await _finish(case)
    async with owner_original(case.factory) as original:
        observed = await original.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT g.consumed_at,g.revoked_at,r.retired_at FROM authentication_grants g "
                    "JOIN owner_lockout_retirement_receipts r ON r.run_id=? WHERE g.id=?",
                    (str(case.run_id), case.run.factors.recovery_grant_id),
                ).one()
            )
        )
    assert observed == (utc_storage(case.clock.now()),) * 3


async def test_historical_replay_after_expiry_and_normal_authority_movement_has_no_writes(
    lockout_case,
):
    case = lockout_case
    first = await _finish(case)
    case.clock.advance(121)
    async with owner_original(case.factory) as original:
        await original.webauthn_credentials.update_sign_count_in_uow(
            first.replacement_credential_id,
            current_sign_count=0,
            new_sign_count=1,
            now=case.clock.now(),
        )
        await original.commit()
    # Real new PIN grant is unrelated later authority, not a fabricated login or
    # qualification; historical replay must not apply immediate global selectors.
    challenge = await case.services.authentication.start(
        AuthenticationRequest(
            subject_id=OWNER_ID,
            binding=case.run.binding,
            requested_assurance=AssuranceLevel.PIN_VERIFIED,
        )
    )
    new_grant = await case.services.authentication.verify(
        AuthenticationResponse(
            challenge_id=challenge.challenge_id,
            response=PIN,
            occurred_at=case.clock.now(),
        )
    )
    assert str(new_grant.grant_id) != case.run.factors.pin_grant_id
    before = await case.snapshot()
    assert await _finish(case) == first
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


async def test_exact_frozen_prior_member_change_denies_without_writes(lockout_case):
    case = lockout_case
    async with owner_original(case.factory) as original:
        await original.webauthn_credentials.revoke_in_uow(
            case.old_ids[0], HOUSEHOLD_ID, revoked_at=case.clock.now()
        )
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_prior_authority_changed$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_run_mac_change_denies_without_consuming_final_grant(lockout_case):
    case = lockout_case
    async with owner_original(case.factory) as original:
        await original.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET integrity_hmac=? WHERE id=?",
                    (bytes(32), str(case.run_id)),
                ).rowcount
            )
        )
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_record_authentication_failed$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_two_finishers_busy_then_exact_same_run_retry_converges(lockout_case, monkeypatch):
    case = lockout_case
    entered, release = asyncio.Event(), asyncio.Event()
    real = SqlOwnerLockoutRepository.require_no_inflight_owner_claims_in_uow

    async def pause_in_original(repository, scope):
        await real(repository, scope)
        entered.set()
        await asyncio.wait_for(release.wait(), timeout=10)

    with monkeypatch.context() as injection:
        injection.setattr(
            SqlOwnerLockoutRepository, "require_no_inflight_owner_claims_in_uow", pause_in_original
        )
        first = asyncio.create_task(_finish(case))
        primary = None
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            with pytest.raises(PermissionError, match="^ownership_busy$"):
                await _finish(case)
        except BaseException as error:
            primary = error
            raise
        finally:
            release.set()
            try:
                result = await asyncio.wait_for(first, timeout=10)
            except BaseException as cleanup:
                if primary is None:
                    raise
                primary.add_note(f"lockout_finisher_cleanup:{type(cleanup).__name__}")
    before = await case.snapshot()
    assert await _finish(case) == result
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (1, 1, 2)
    assert case.replacement_insert_calls == 1


async def test_cancellation_after_epoch_write_rolls_back_original_before_observer(
    lockout_case, monkeypatch
):
    case = lockout_case
    before = await case.snapshot()
    entered, release = asyncio.Event(), asyncio.Event()
    real = SqlOwnerLockoutRepository.advance_recovery_generation_in_uow

    async def pause_after_epoch(repository, *args, **kwargs):
        await real(repository, *args, **kwargs)
        entered.set()
        await asyncio.wait_for(release.wait(), timeout=10)

    with monkeypatch.context() as injection:
        injection.setattr(
            SqlOwnerLockoutRepository, "advance_recovery_generation_in_uow", pause_after_epoch
        )
        pending = asyncio.create_task(case.committer.finish(case.run_id, case.proof))
        try:
            await asyncio.wait_for(entered.wait(), timeout=10)
            pending.cancel()
            with pytest.raises(asyncio.CancelledError):
                await asyncio.wait_for(pending, timeout=10)
        finally:
            release.set()
            if not pending.done():
                pending.cancel()
                with suppress(asyncio.CancelledError):
                    await asyncio.wait_for(pending, timeout=10)
    # Opening this real observer would fail/hang if original writer custody had
    # escaped; additionally compare every durable row to the pre-finish image.
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)


async def test_qualified_terminal_state_without_real_qualification_denies_as_history(lockout_case):
    case = lockout_case
    await _finish(case)
    async with owner_original(case.factory) as original:
        committed = await original.owner_lockout.load_in_uow(case.run_id)
        # Negative storage seed only: no qualification or login-evidence writer
        # is invoked, and this state must never be accepted as a completed drill.
        invalid = OwnerLockoutRun.model_validate(
            {**committed.model_dump(), "state": "replacement_login_verified", "revision": 5},
            strict=True,
        )
        values = _sealed_run(invalid, case.authenticator)
        await original.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    (
                        "UPDATE owner_lockout_runs SET "
                        "state=?,revision=?,integrity_key_id=?,integrity_hmac=? WHERE id=?"
                    ),
                    (
                        values["state"],
                        values["revision"],
                        values["integrity_key_id"],
                        values["integrity_hmac"],
                        str(case.run_id),
                    ),
                ).rowcount
            )
        )
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_qualification_missing$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1


@pytest.mark.parametrize("collision", ["credential_id", "public_key"])
async def test_existing_credential_material_collision_denies_before_retirement(
    lockout_case, collision
):
    case = lockout_case
    copied = replace(
        case.run.candidate.canonical_record(case.run.reservation, case.clock.now()), id=uuid4()
    )
    if collision == "public_key":
        other_id = b"separate credential id with reused candidate public key"
        copied = replace(
            copied,
            credential_id_bytes=other_id,
            credential_id_sha256=hashlib.sha256(other_id).digest(),
        )
    async with owner_original(case.factory) as original:
        await original.webauthn_credentials.insert_in_uow(copied)
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_replacement_credential_collision$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0


async def test_retirement_wins_denies_real_pending_claim_and_proposal_consumers(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    await _finish(case)
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        # Authentication is genuine: this loader verifies the immutable claim
        # MAC. Retirement does not invent a subject-revoked claim disposition.
        assert (
            await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id)
            == old.claim
        )
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await case.actions.proposals.require_pending_current_in_uow(
                original,
                old.proposal.proposal_id,
                old.grant.binding,
            )
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        with pytest.raises(PermissionError, match="^action_execution_claim_authority_mismatch$"):
            await original.action_execution_claims.claim(
                proposal_id=old.proposal.proposal_id,
                grant_id=old.grant.grant_id,
                provider_name=old.claim.provider_name,
                now=case.clock.now(),
            )
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(
                original,
                old.grant.grant_id,
                old.grant.binding,
            )
        projection = await original.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    (
                        "SELECT status,execution_receipt_id,authority_retired_at FROM "
                        "action_proposals WHERE id=?"
                    ),
                    (str(old.proposal.proposal_id),),
                ).one()
            )
        )
        assert projection == ("pending", None, utc_storage(case.clock.now()))
        await original.rollback()
    # The same authentic encrypted draft/source idempotency path also denies.
    with pytest.raises(PermissionError, match="^owner_authority_retired$"):
        await case.actions.proposals.stage(old.draft, old.context)
    assert await case.snapshot() == before


@pytest.mark.parametrize("state", ["sent", "ambiguous"])
async def test_authenticated_prior_sent_or_ambiguous_claim_blocks_finish_without_writes(
    lockout_case, state
):
    case, old = lockout_case, lockout_case.old_action
    async with owner_original(case.factory) as original:
        # This positive transition traverses the real proposal, exact binding,
        # consumed local grant, expiry and assurance checks in this same writer.
        transitioned = await original.action_execution_claims.mark_sent(
            old.claim.claim_id, case.clock.now()
        )
        assert transitioned.state == "sent" and transitioned.sent_at == case.clock.now()
        if state == "ambiguous":
            transitioned, changed = await original.action_execution_claims.mark_ambiguous_once(
                old.claim.claim_id,
                case.clock.now(),
            )
            assert changed and transitioned.state == "ambiguous"
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
        await _finish(case)
    assert await case.snapshot() == before
    assert await case.canonical_counts() == (0, 0, 1)
    assert case.replacement_insert_calls == 0
    async with owner_original(case.factory) as original:
        assert (
            await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id)
            == transitioned
        )
        assert await original.owner_lockout.load_in_uow(case.run_id) == case.run


async def test_rolled_back_sent_transition_preserves_pending_claim_then_retirement_wins(
    lockout_case,
):
    case, old = lockout_case, lockout_case.old_action
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        sent = await original.action_execution_claims.mark_sent(
            old.claim.claim_id, case.clock.now()
        )
        assert sent.state == "sent"
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert await case.snapshot() == before
    await _finish(case)
    async with owner_original(case.factory) as original:
        assert (
            await original.action_execution_claims.get_by_proposal(old.proposal.proposal_id)
            == old.claim
        )
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.action_execution_claims.mark_sent(old.claim.claim_id, case.clock.now())
        await original.rollback()


async def test_coordinator_pending_retry_rechecks_real_retired_authority(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        retry = await case.actions.coordinator.execute_in_uow(
            original,
            old.proposal.proposal_id,
            old.grant.grant_id,
        )
        assert type(retry) is PreparedExternalExecution and not retry.claim_created
        assert retry.claim_id == old.claim.claim_id
        await original.rollback()
    assert await case.snapshot() == before
    await _finish(case)
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.actions.coordinator.execute_in_uow(
                original,
                old.proposal.proposal_id,
                old.grant.grant_id,
            )
        await original.rollback()
    with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
        await asyncio.wait_for(
            case.actions.coordinator.complete_post_commit(old.claim.claim_id), 10
        )
    assert case.actions.endpoint.calls == []
    assert await case.snapshot() == before


@pytest.mark.parametrize("lockout_case", ["completed_action"], indirect=True)
async def test_completed_exact_action_replays_after_retirement_without_live_grant_or_writes(
    lockout_case,
):
    case, old = lockout_case, lockout_case.old_action
    assert old.receipt is not None and old.claim.state == "succeeded"
    assert len(case.actions.endpoint.calls) == 1
    history = dict(await case.snapshot())
    await _finish(case)
    retired = dict(await case.snapshot())
    for table in ("action_execution_claims", "action_receipts", "action_proposals"):
        assert retired[table] == history[table]
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(
                original, old.grant.grant_id, old.grant.binding
            )
        assert (
            await case.actions.coordinator.execute_in_uow(
                original,
                old.proposal.proposal_id,
                old.grant.grant_id,
            )
            == old.receipt
        )
        await case.actions.coordinator.require_durable_acceptance_in_uow(
            original,
            proposal_id=old.proposal.proposal_id,
            grant_id=old.grant.grant_id,
            claim_id=old.claim.claim_id,
            provider_name=old.claim.provider_name,
            receipt=old.receipt,
        )
        await original.rollback()
    assert (
        await asyncio.wait_for(
            case.actions.coordinator.complete_post_commit(old.claim.claim_id), 10
        )
        == old.receipt
    )
    assert await case.snapshot() == tuple(retired.items())
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lockout_case", ["completed_action"], indirect=True)
async def test_retired_completed_replay_still_requires_authentic_receipt(lockout_case):
    case, old = lockout_case, lockout_case.old_action
    await _finish(case)
    async with owner_original(case.factory) as original:
        assert (
            await original.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
                        (bytes(32), str(old.receipt.receipt_id)),
                    ).rowcount
                )
            )
            == 1
        )
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^action_receipt_authentication_failed$"):
        await asyncio.wait_for(
            case.actions.coordinator.execute(old.proposal.proposal_id, old.grant.grant_id), 10
        )
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lost_response", [False, True])
async def test_durable_sent_wins_before_finish_and_ambiguous_remains_blocking(
    lockout_case, lost_response
):
    case, old = lockout_case, lockout_case.old_action
    endpoint = case.actions.endpoint
    endpoint.pause, endpoint.fail_after_send = True, lost_response
    worker = _tracked_worker(
        case.factory, case.actions.coordinator.complete_post_commit(old.claim.claim_id)
    )
    primary = None
    try:
        await asyncio.wait_for(endpoint.entered.wait(), 10)
        assert len(endpoint.observed) == 1 and endpoint.observed[0].state == "sent"
        before = await case.snapshot()
        with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
            await _finish(case)
        assert await case.snapshot() == before
        assert await case.canonical_counts() == (0, 0, 1)
        endpoint.release.set()
        if lost_response:
            with pytest.raises(
                PermissionError, match="^execution_ambiguous_requires_reconciliation$"
            ):
                await asyncio.wait_for(asyncio.shield(worker), 10)
            async with owner_original(case.factory) as original:
                ambiguous = await original.action_execution_claims.get_by_proposal(
                    old.proposal.proposal_id
                )
                assert ambiguous.state == "ambiguous" and ambiguous.receipt_id is None
            before = await case.snapshot()
            with pytest.raises(PermissionError, match="^owner_lockout_external_effect_unresolved$"):
                await _finish(case)
            assert await case.snapshot() == before
        else:
            receipt = await asyncio.wait_for(asyncio.shield(worker), 10)
            async with owner_original(case.factory) as original:
                succeeded = await original.action_execution_claims.get_by_proposal(
                    old.proposal.proposal_id
                )
                assert succeeded.state == "succeeded" and succeeded.receipt_id == receipt.receipt_id
        assert len(endpoint.calls) == 1 and case.replacement_insert_calls == 0
    except BaseException as error:
        primary = error
        raise
    finally:
        await _settle_worker(case.factory, worker, endpoint.release, primary)


async def test_retirement_commits_before_waiting_completion_opens_its_writer(
    lockout_case, monkeypatch
):
    from contextlib import asynccontextmanager

    from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

    case, old = lockout_case, lockout_case.old_action
    coordinator_scope = case.actions.coordinator._scope
    entered, release = asyncio.Event(), asyncio.Event()
    real_open = AtomicMutationScope.open
    opened = []

    @asynccontextmanager
    async def pause_before_original(scope):
        if scope is coordinator_scope:
            entered.set()
            await asyncio.wait_for(release.wait(), 10)
        async with real_open(scope) as original:
            if scope is coordinator_scope:
                opened.append(original)
            yield original

    primary = None
    with monkeypatch.context() as injection:
        injection.setattr(AtomicMutationScope, "open", pause_before_original)
        worker = _tracked_worker(
            case.factory, case.actions.coordinator.complete_post_commit(old.claim.claim_id)
        )
        try:
            await asyncio.wait_for(entered.wait(), 10)
            assert opened == []  # No competing SQL original yet: retirement wins.
            await _finish(case)
            before = await case.snapshot()
            release.set()
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                await asyncio.wait_for(asyncio.shield(worker), 10)
            assert len(opened) == 1 and opened[0].terminal_release_complete
            assert opened[0].transaction_outcome.state == "rolled_back"
            assert await case.snapshot() == before
            assert case.actions.endpoint.calls == []
        except BaseException as error:
            primary = error
            raise
        finally:
            await _settle_worker(case.factory, worker, release, primary)


async def _prepared_history(case):
    old = case.old_prepared
    assert old is not None
    async with owner_original(case.factory) as original:
        return await original.prepared_mutations._lock_by_scope_raw(
            old.context.principal.admin_session_id,
            old.idempotency_key,
        )


@pytest.mark.parametrize("lockout_case", ["prepared_open", "prepared_pending"], indirect=True)
async def test_genuine_prepared_work_is_fenced_without_restoring_retired_authority(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is None
    assert old.record.state in {"open", "external_pending"}
    assert await _prepared_history(case) == old.record
    await _finish(case)
    retired = replace(old.record, authority_retired_at=case.clock.now())
    assert await _prepared_history(case) == retired
    before = await case.snapshot()
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await old.authority.require_current_in_uow(original, old.context, case.clock.now())
        with pytest.raises(PermissionError, match="^owner_authority_retired$"):
            await original.prepared_mutations.require_for_session(
                old.prepared.id,
                old.context.principal.admin_session_id,
                old.idempotency_key,
                now=case.clock.now(),
            )
    for idempotency in (old.idempotency_key, uuid4()):
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await asyncio.wait_for(
                old.coordinator.prepare(old.context, old.intent, idempotency), 10
            )
    # Open records are denied by the real prepared repository first. Existing
    # external_pending records remain readable, but cannot start a new send.
    reason = (
        "owner_authority_retired"
        if old.record.state == "open"
        else "current_owner_authority_required"
    )
    with pytest.raises(PermissionError, match=f"^{reason}$"):
        await asyncio.wait_for(
            old.coordinator.execute(
                old.context,
                old.intent,
                old.idempotency_key,
                old.grant.grant_id,
            ),
            10,
        )
    if old.record.state == "external_pending":
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await asyncio.wait_for(
                case.actions.coordinator.complete_post_commit(old.record.claim_id), 10
            )
    assert case.actions.endpoint.calls == []
    assert await case.snapshot() == before
    assert await _prepared_history(case) == retired


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_completed_external_pending_reconciles_only_metadata_after_retirement(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    assert old.record.state == "external_pending" and old.record.receipt_id is None
    assert len(case.actions.endpoint.calls) == 1
    completed = dict(await case.snapshot())
    replacement = await _finish(case)
    retired = replace(old.record, authority_retired_at=case.clock.now())
    assert await _prepared_history(case) == retired
    before = dict(await case.snapshot())
    for table in ("action_execution_claims", "action_receipts", "webauthn_session_authorities"):
        assert before[table] == completed[table]
    async with owner_original(case.factory) as original:
        with pytest.raises(PermissionError, match="^current_owner_authority_required$"):
            await old.authority.require_current_in_uow(original, old.context, case.clock.now())
        with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
            await case.services.authentication.require_consumed_context_in_uow(
                original, old.grant.grant_id, old.grant.binding
            )
    case.clock.advance(301)
    assert case.clock.now() > old.record.expires_at
    assert (
        await asyncio.wait_for(
            old.coordinator.execute(
                old.context,
                old.intent,
                old.idempotency_key,
                old.grant.grant_id,
            ),
            10,
        )
        == old.receipt
    )
    executed = replace(
        retired,
        state="executed",
        receipt_id=old.receipt.receipt_id,
        executed_at=old.receipt.occurred_at,
    )
    assert await _prepared_history(case) == executed
    after = dict(await case.snapshot())
    assert after["prepared_mutations"] != before["prepared_mutations"]
    assert {key: value for key, value in after.items() if key != "prepared_mutations"} == {
        key: value for key, value in before.items() if key != "prepared_mutations"
    }
    # Both exact owner history and the authenticated lockout effect loader allow
    # only this completed-before-retirement metadata movement. Neither can send.
    assert (
        await asyncio.wait_for(
            old.coordinator.execute(
                old.context,
                old.intent,
                old.idempotency_key,
                old.grant.grant_id,
            ),
            10,
        )
        == old.receipt
    )
    assert await _finish(case) == replacement
    assert dict(await case.snapshot()) == after
    assert len(case.actions.endpoint.calls) == 1
    assert await case.canonical_counts() == (1, 1, 2)


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_retired_prepared_reconciliation_rejects_receipt_mac_without_metadata_write(
    lockout_case,
):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    await _finish(case)
    retired = await _prepared_history(case)
    async with owner_original(case.factory) as original:
        assert (
            await original.run_sync(
                lambda tx: (
                    tx.exec_driver_sql(
                        "UPDATE action_receipts SET receipt_hmac=? WHERE id=?",
                        (bytes(32), str(old.receipt.receipt_id)),
                    ).rowcount
                )
            )
            == 1
        )
        await original.commit()
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^action_receipt_authentication_failed$"):
        await asyncio.wait_for(
            old.coordinator.execute(
                old.context,
                old.intent,
                old.idempotency_key,
                old.grant.grant_id,
            ),
            10,
        )
    assert await _prepared_history(case) == retired
    assert retired.state == "external_pending" and retired.receipt_id is None
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


@pytest.mark.parametrize("lockout_case", ["prepared_completed"], indirect=True)
async def test_retired_prepared_history_rejects_different_grant_without_writes(lockout_case):
    case, old = lockout_case, lockout_case.old_prepared
    assert old is not None and old.receipt is not None
    await _finish(case)
    before = await case.snapshot()
    with pytest.raises(PermissionError, match="^prepared_mutation_external_mismatch$"):
        await asyncio.wait_for(
            old.coordinator.execute(
                old.context,
                old.intent,
                old.idempotency_key,
                uuid4(),
            ),
            10,
        )
    assert await case.snapshot() == before
    assert len(case.actions.endpoint.calls) == 1


async def test_successful_commit_with_lost_response_reconciles_after_ceremony_expiry(
    lockout_case,
    monkeypatch,
):
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork

    original_commit = UnitOfWork.commit
    crossed = False

    def commit_then_lose_response(tx):
        nonlocal crossed
        original_commit(tx)
        if not crossed:
            crossed = True
            lockout_case.clock.advance(121)
            raise RuntimeError("synthetic_lost_commit_response")

    monkeypatch.setattr(UnitOfWork, "commit", commit_then_lose_response)
    result = await asyncio.wait_for(
        lockout_case.committer.finish(lockout_case.run_id, lockout_case.proof),
        timeout=10,
    )
    assert crossed
    assert result.state == "replacement_committed"
    assert await lockout_case.canonical_counts() == (1, 1, 2)
    # Readback accepts authenticated committed effects, despite expired original
    # factors/challenge. It must not call the pending-factor validator again.
    assert (
        lockout_case.factor_validation_calls == 2
    )  # initial check and exact-selection recheck; never readback
    assert lockout_case.replacement_insert_calls == 1


@pytest.mark.parametrize("failure_boundary", ["factory", "bind"])
async def test_readback_setup_failure_preserves_original_commit_error(
    lockout_case,
    monkeypatch,
    failure_boundary,
):
    from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
    from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
    from tuntun_core.deploy.owner_lockout_scope import _ClosedEnrollmentLease

    from tests.fixtures.owner_lockout_custody import (
        close_owner_original,
        owner_custody_for,
        require_owner_originals_released,
    )
    from tests.owner_lockout_support import _canonical_await

    primary = RuntimeError("synthetic_original_commit_response_lost")
    original_commit = UnitOfWork.commit
    factory_call = AsyncUnitOfWorkFactory.__call__
    bind = _ClosedEnrollmentLease.bind_original
    committed = False
    issued = []

    def commit_then_raise(tx):
        nonlocal committed
        original_commit(tx)
        if not committed:
            committed = True
            raise primary

    def allocate(factory):
        if factory is lockout_case.factory and committed and failure_boundary == "factory":
            raise RuntimeError("synthetic_readback_factory_denied")
        original = factory_call(factory)
        if factory is lockout_case.factory:
            issued.append(original)
        return original

    def bind_original(lease, original):
        if committed and failure_boundary == "bind":
            raise RuntimeError("synthetic_readback_bind_denied")
        return bind(lease, original)

    async def invoke_and_close_allocations():
        operation_primary = None
        try:
            return await lockout_case.committer.finish(lockout_case.run_id, lockout_case.proof)
        except BaseException as error:
            operation_primary = error
            raise
        finally:
            for original in reversed(issued):
                await close_owner_original(lockout_case.factory, original, operation_primary)

    monkeypatch.setattr(UnitOfWork, "commit", commit_then_raise)
    monkeypatch.setattr(AsyncUnitOfWorkFactory, "__call__", allocate)
    monkeypatch.setattr(_ClosedEnrollmentLease, "bind_original", bind_original)
    with pytest.raises(RuntimeError) as error:
        await _canonical_await(lockout_case.factory, invoke_and_close_allocations())
    assert error.value is primary
    assert any("readback_setup_unresolved" in note for note in primary.__notes__)
    assert issued[0].terminal_release_complete
    assert issued[0].transaction_outcome.state == "committed"
    assert issued[0].transaction_outcome.exit_complete
    if failure_boundary == "factory":
        assert len(issued) == 1
    else:
        assert len(issued) == 2
        # Genuine aclose ran on the allocating finish task; no native outcome
        # is manufactured for an original that never entered.
        assert issued[1].terminal_release_complete
        assert issued[1].transaction_outcome is None
    require_owner_originals_released(owner_custody_for(lockout_case.factory))
    monkeypatch.undo()
    assert await lockout_case.canonical_counts() == (1, 1, 2)


async def _canonical_row(case, table, identifier):
    assert table in {"webauthn_challenges", "authentication_grants", "webauthn_credentials"}
    return await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: dict(
                tx.exec_driver_sql(
                    f"SELECT * FROM {table} WHERE id=?",
                    (str(identifier),),
                )
                .mappings()
                .one()
            ),
        ),
    )


async def _canonical_test_snapshot(case):
    return dict(await _canonical_await(case.factory, _canonical_snapshot(case.factory)))


async def _canonical_test_finish(case):
    assert case.canonical_consumers is not None
    assert case.canonical_consumers.created_at < utc_storage(case.clock.now())
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    after = await _canonical_test_snapshot(case)
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    return after


def _assert_only_canonical_rate_admission(before, after, now):
    assert set(before) == set(after)
    rows = before["webauthn_rate_limits"]
    assert len(rows) == 1
    source, window, last_request, count = rows[0]
    # Exact current fixture budget: two original options, genuine old-login
    # options + assertion, and pending-registration options. DPoP has no admission.
    assert count == 5 and window == last_request and window < utc_storage(now)
    expected = dict(before)
    expected["webauthn_rate_limits"] = ((source, window, utc_storage(now), count + 1),)
    assert after == expected


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
async def test_retirement_consumes_subject_null_login_and_denies_real_assertion(lockout_case):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    pending = case.old_canonical.open_login
    history = case.old_canonical.consumed_login
    assert pending.subject_id is None and pending.household_id == HOUSEHOLD_ID
    assert pending.capability == "owner_admin" and pending.consumed_at is None
    assert old.credential.sign_count == 1
    # Real cryptographic positive control, with the still-current old credential.
    verified = case.old_canonical.service._verify_assertion(
        old.login_request.assertion,
        pending.challenge_bytes,
        old.credential,
    )
    assert verified.user_verified and verified.new_sign_count == 2
    pending_before = await _canonical_row(case, "webauthn_challenges", pending.id)
    history_before = await _canonical_row(case, "webauthn_challenges", history.id)
    assert pending_before["consumed_at"] is None
    assert history_before["consumed_at"] == old.created_at
    await _canonical_test_finish(case)
    assert await _canonical_row(case, "webauthn_challenges", pending.id) == {
        **pending_before,
        "consumed_at": utc_storage(case.clock.now()),
    }
    assert await _canonical_row(case, "webauthn_challenges", history.id) == history_before
    before = await _canonical_test_snapshot(case)
    with pytest.raises(PermissionError, match="^webauthn_challenge_not_open$"):
        await _canonical_await(
            case.factory,
            case.old_canonical.service.verify_passkey_assertion(
                old.login_request,
            ),
        )
    after = await _canonical_test_snapshot(case)
    _assert_only_canonical_rate_admission(before, after, case.clock.now())
    # This also proves no new session/proof, sign-count change, login evidence,
    # qualification, action/finance effect, second replacement or retirement write.
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
async def test_retirement_consumes_pending_registration_without_new_credential(lockout_case):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    pending = old.registration_challenge
    assert pending.subject_id == OWNER_ID and pending.consumed_at is None
    assert pending.credential_id is not None
    assert str(pending.credential_id) != case.run.reservation.reserved_credential_id
    verified = case.old_canonical.service._verifier.verify_registration(
        attestation=old.registration_request.attestation,
        expected_challenge=pending.challenge_bytes,
        expected_user_handle=old.credential.user_handle,
    )
    assert verified.user_verified and verified.credential_id == b"old pending owner registration"
    pending_before = await _canonical_row(case, "webauthn_challenges", pending.id)
    grant_before = await _canonical_row(
        case, "authentication_grants", old.registration_grant.grant_id
    )
    assert pending_before["consumed_at"] is None
    assert grant_before["consumed_at"] == old.created_at and grant_before["revoked_at"] is None
    await _canonical_test_finish(case)
    assert await _canonical_row(case, "webauthn_challenges", pending.id) == {
        **pending_before,
        "consumed_at": utc_storage(case.clock.now()),
    }
    assert await _canonical_row(case, "authentication_grants", old.registration_grant.grant_id) == {
        **grant_before,
        "revoked_at": utc_storage(case.clock.now()),
    }
    before = await _canonical_test_snapshot(case)
    with pytest.raises(PermissionError, match="^webauthn_challenge_not_open$"):
        await _canonical_await(
            case.factory,
            case.old_canonical.service.verify_passkey_registration(
                old.registration_request,
                old.context,
            ),
        )
    after = await _canonical_test_snapshot(case)
    _assert_only_canonical_rate_admission(before, after, case.clock.now())
    pending_count = await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: tx.exec_driver_sql(
                "SELECT count(*) FROM webauthn_credentials WHERE id=? OR credential_id_sha256=?",
                (str(pending.credential_id), hashlib.sha256(verified.credential_id).digest()),
            ).scalar_one(),
        ),
    )
    assert pending_count == 0
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
@pytest.mark.parametrize("grant_state", ["unused", "consumed"])
async def test_retired_grant_rejected_by_independent_canonical_step_up_consumers(
    lockout_case, grant_state
):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    grant = old.unused_grant if grant_state == "unused" else old.consumed_grant
    row_before = await _canonical_row(case, "authentication_grants", grant.grant_id)
    assert row_before["consumed_at"] == (None if grant_state == "unused" else old.created_at)
    assert row_before["revoked_at"] is None and grant.expires_at > case.clock.now()
    await _canonical_test_finish(case)
    assert await _canonical_row(case, "authentication_grants", grant.grant_id) == {
        **row_before,
        "revoked_at": utc_storage(case.clock.now()),
    }
    before = await _canonical_test_snapshot(case)

    def deny_both(tx):
        arguments = old.grant_arguments(grant, case.clock.now())
        # Deliberately enter the independent canonical grant checks directly:
        # no earlier session/challenge check may mask a missing revoked guard.
        for consumer in (_require_credential_step_up_grant, _consume_credential_step_up_grant):
            with pytest.raises(PermissionError, match="^auth_grant_revoked$"):
                consumer(tx, **arguments)

    await _canonical_await(case.factory, _canonical_sql(case.factory, deny_both))
    assert await _canonical_test_snapshot(case) == before
    assert before["owner_lockout_login_evidence"] == before["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["canonical_consumers"], indirect=True)
async def test_retired_old_loopback_proof_denies_without_nonce_or_replay_write(lockout_case):
    case, old = lockout_case, lockout_case.canonical_consumers
    assert old is not None
    request = old.pending_loopback_proof
    verified = LoopbackDpopVerifier(
        proof_public_key_p256_jwk_json=old.proof_public_jwk,
    ).verify(request, expected_nonce=old.pending_nonce, now=case.clock.now())
    token_hash = hashlib.sha256(request.token.encode("ascii")).digest()
    assert verified.token_sha256 == token_hash

    def read_old(tx):
        proof = dict(
            tx.exec_driver_sql(
                "SELECT * FROM loopback_session_proofs WHERE token_sha256=?",
                (token_hash,),
            )
            .mappings()
            .one()
        )
        session = dict(
            tx.exec_driver_sql(
                "SELECT * FROM admin_sessions WHERE id=?",
                (str(old.context.principal.admin_session_id),),
            )
            .mappings()
            .one()
        )
        replay_count = tx.exec_driver_sql(
            "SELECT count(*) FROM loopback_dpop_replays WHERE jti_sha256=?",
            (verified.jti_sha256,),
        ).scalar_one()
        return proof, session, replay_count

    proof_before, session_before, replay_count = await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, read_old),
    )
    assert proof_before["admin_session_id"] == session_before["id"]
    assert proof_before["proof_public_key_p256_jwk_json"] == old.proof_public_jwk
    assert (
        proof_before["current_nonce_sha256"] == hashlib.sha256(old.pending_nonce.encode()).digest()
    )
    assert proof_before["revoked_at"] is None and session_before["revoked_at"] is None
    assert replay_count == 0
    assert old.context.principal.idle_expires_at > case.clock.now()
    assert old.context.principal.absolute_expires_at > case.clock.now()
    await _canonical_test_finish(case)
    proof_after, session_after, replay_count = await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, read_old),
    )
    assert proof_after == {**proof_before, "revoked_at": utc_storage(case.clock.now())}
    assert session_after == {
        **session_before,
        "revoked_at": utc_storage(case.clock.now()),
        "session_version": session_before["session_version"] + 1,
    }
    assert replay_count == 0
    before = await _canonical_test_snapshot(case)
    with pytest.raises(PermissionError, match="^loopback_token_required$"):
        await _canonical_await(case.factory, case.old_canonical.service.verify_once(request))
    assert await _canonical_test_snapshot(case) == before
    assert before["owner_lockout_login_evidence"] == before["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


@pytest.mark.parametrize("lockout_case", ["child_memory_consumer"], indirect=True)
async def test_direct_child_memory_writer_denies_retired_old_owner_proof(lockout_case):
    case, old = lockout_case, lockout_case.old_child_memory
    assert old is not None and old.created_at < utc_storage(case.clock.now())
    assert old.auth.subject_id == OWNER_ID and old.auth.binding == old.action.binding
    assert old.auth.assurance is AssuranceLevel.PASSKEY_VERIFIED
    assert old.auth.assurance_source == "passkey"
    before = await _canonical_test_snapshot(case)

    def read_authority(tx):
        grant = dict(
            tx.exec_driver_sql(
                "SELECT * FROM authentication_grants WHERE id=?",
                (str(old.auth.grant_id),),
            )
            .mappings()
            .one()
        )
        action = dict(
            tx.exec_driver_sql(
                "SELECT * FROM action_proposals WHERE id=?",
                (str(old.action.binding.proposal_id),),
            )
            .mappings()
            .one()
        )
        return grant, action

    grant_before, action_before = await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, read_authority),
    )
    assert grant_before["consumed_at"] == old.created_at and grant_before["revoked_at"] is None
    assert action_before["status"] == "pending" and action_before["authority_retired_at"] is None
    assert old.action.draft.expires_at > case.clock.now()
    # Same valid lower proof remains accepted immediately before actual retirement.
    result = await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: _old_child_write(tx, old, case.clock.now()),
        ),
    )
    assert result.memory_id == old.memory.memory_id
    assert await _canonical_test_snapshot(case) == before
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    assert result.state == "replacement_committed" and result.revision == 4
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    assert case.factor_validation_calls == 2 and case.replacement_insert_calls == 1
    grant_after, action_after = await _canonical_await(
        case.factory,
        _canonical_sql(case.factory, read_authority),
    )
    now_text = utc_storage(case.clock.now())
    assert grant_after == {**grant_before, "revoked_at": now_text}
    assert action_after == {**action_before, "authority_retired_at": now_text}
    after_finish = await _canonical_test_snapshot(case)
    for table in (
        "subjects",
        "current_owner_authority",
        "consent_receipts",
        "memory_proposals",
        "memory_records",
        "memory_proposal_child_authorities",
        "memory_record_child_authorities",
        "memory_approval_request_evidence",
        "memory_approval_event_evidence",
    ):
        assert after_finish[table] == before[table]

    def denied(tx):
        # Deliberately call the lower writer with the authentic old action/auth
        # and a proof bound to this exact transaction. No earlier live loader
        # can mask a missing direct SQL retirement guard.
        with pytest.raises(
            PermissionError, match="^child memory mutation requires action-backed approval$"
        ):
            _old_child_write(tx, old, case.clock.now())

    await _canonical_await(case.factory, _canonical_sql(case.factory, denied))
    assert await _canonical_test_snapshot(case) == after_finish
    assert (
        after_finish["owner_lockout_login_evidence"]
        == after_finish["owner_lockout_qualifications"]
        == ()
    )
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1


_RETIREMENT_FAMILIES = (
    "action_proposals",
    "admin_sessions",
    "auth_credentials",
    "authentication_challenges",
    "authentication_grants",
    "lan_admin_sessions",
    "local_presence_receipts",
    "loopback_session_proofs",
    "prepared_mutations",
    "webauthn_challenges",
    "webauthn_credentials",
)


async def _preservation_observation(case):
    assert case.preserved_rows is not None
    return await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: _preservation_rows_in_tx(tx, case.preserved_rows),
        ),
    )


def _require_one_finish_original(custody, start, state):
    require_owner_observation(custody)
    issued = custody["originals"][start:]
    assert len(issued) == 1
    original, worker = issued[0]
    assert worker is not None and worker.done()
    assert original.terminal_release_complete
    assert original.transaction_outcome is not None
    assert original.transaction_outcome.state == state
    assert original.transaction_outcome.exit_complete
    return original


async def _require_committed_preservation(case, expected_controls, before):
    async with owner_original(case.factory) as original:
        run = await original.owner_lockout.load_in_uow(case.run_id)
        view = await original.owner_lockout.require_committed_effects_in_uow(run)
        await original.rollback()
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete and original.terminal_release_complete
    assert run.state == "replacement_committed" and view.state == "replacement_committed"
    assert await _preservation_observation(case) == expected_controls
    after = dict(await _canonical_await(case.factory, case.snapshot()))
    for table in ("households", "subjects", "current_owner_authority", "installation_ownership"):
        assert after[table] == before[table]
    assert after["owner_lockout_login_evidence"] == after["owner_lockout_qualifications"] == ()
    assert await _canonical_await(case.factory, case.canonical_counts()) == (1, 1, 2)
    assert case.replacement_insert_calls == 1
    assert case.actions.endpoint.calls == []


@pytest.mark.parametrize("lockout_case", ["preservation"], indirect=True)
async def test_finish_preserves_unrelated_relational_rows_and_owner_nonadmin_credentials(
    lockout_case,
):
    case = lockout_case
    assert case.preserved_rows is not None and case.old_prepared is not None
    assert set(case.run.reservation.retirement_intent.counts.model_dump()) == set(
        _RETIREMENT_FAMILIES
    )
    assert all(case.run.reservation.retirement_intent.counts.model_dump().values())
    before = dict(await _canonical_await(case.factory, case.snapshot()))
    controls = await _preservation_observation(case)
    assert set(dict(controls)) == {"subjects", *_RETIREMENT_FAMILIES}
    custody = owner_custody_for(case.factory)
    require_owner_observation(custody)
    start = len(custody["originals"])
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    _require_one_finish_original(custody, start, "committed")
    assert result.replacement_credential_id == UUID(case.run.reservation.reserved_credential_id)
    await _canonical_await(case.factory, _require_committed_preservation(case, controls, before))
    assert case.factor_validation_calls == 2


@pytest.mark.parametrize("lockout_case", ["preservation"], indirect=True)
@pytest.mark.parametrize("boundary", (*_RETIREMENT_FAMILIES, "receipt_insert"))
async def test_each_retirement_family_and_receipt_failure_rolls_back_before_same_run_retry(
    lockout_case,
    monkeypatch,
    boundary,
):
    case = lockout_case
    assert case.preserved_rows is not None and case.old_prepared is not None
    before = await _canonical_await(case.factory, case.snapshot())
    controls = await _preservation_observation(case)
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    primary = RuntimeError("synthetic_after_real_retirement_" + boundary)
    expected = {}
    seen = dict.fromkeys(_RETIREMENT_FAMILIES, 0)
    writes = dict.fromkeys(_RETIREMENT_FAMILIES, 0)
    checkpoint = {}
    real_retire = SqlOwnerLockoutRepository.retire_prior_owner_authority_in_uow
    real_replace = lockout_sql._replace_member_in_tx
    real_insert = lockout_sql._insert_evidence_in_tx

    async def observe_actual_selection(repository, run, selection, **kwargs):
        assert run == case.run and expected == {}
        expected.update(dict.fromkeys(_RETIREMENT_FAMILIES, 0))
        for member in selection.before:
            assert member.kind in expected
            expected[member.kind] += 1
        assert all(expected.values())
        return await real_retire(repository, run, selection, **kwargs)

    def capture_after_actual_write(tx):
        assert checkpoint == {}
        checkpoint["snapshot"] = _snapshot_in_uow(tx)
        checkpoint["final_grant"] = tuple(
            tx.exec_driver_sql(
                "SELECT consumed_at,revoked_at FROM authentication_grants WHERE id=?",
                (str(case.run.recovery_grant_id),),
            ).one()
        )
        checkpoint["epoch"] = tx.exec_driver_sql(
            "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
            "WHERE household_id=? AND owner_subject_id=?",
            (case.run.scope.household_id, case.run.scope.owner_subject_id),
        ).scalar_one()
        checkpoint["replacement_count"] = tx.exec_driver_sql(
            "SELECT count(*) FROM webauthn_credentials WHERE id=?",
            (case.run.reservation.reserved_credential_id,),
        ).scalar_one()
        checkpoint["receipt_count"] = tx.exec_driver_sql(
            "SELECT count(*) FROM owner_lockout_retirement_receipts WHERE run_id=?",
            (str(case.run_id),),
        ).scalar_one()
        checkpoint["recovery_challenge"] = tx.exec_driver_sql(
            "SELECT consumed_at FROM webauthn_challenges WHERE id=?",
            (case.run.reservation.registration_challenge_id,),
        ).scalar_one()
        raise primary

    def replace_then_fail(tx, kind, original, updates):
        # Always forward real full-row CAS and readback before any injection.
        result = real_replace(tx, kind, original, updates)
        assert dict(result) == {**original, **updates}
        seen[kind] += 1
        writes[kind] += int(bool(updates))
        assert seen[kind] <= expected[kind]
        if boundary == kind and seen[kind] == expected[kind]:
            assert writes[kind] > 0
            capture_after_actual_write(tx)
        return result

    def insert_then_fail(tx, table, values):
        result = real_insert(tx, table, values)
        assert table == "owner_lockout_retirement_receipts"
        if boundary == "receipt_insert":
            assert seen == expected and all(writes.values())
            capture_after_actual_write(tx)
        return result

    custody = owner_custody_for(case.factory)
    require_owner_observation(custody)
    start = len(custody["originals"])
    with monkeypatch.context() as injection:
        injection.setattr(
            SqlOwnerLockoutRepository,
            "retire_prior_owner_authority_in_uow",
            observe_actual_selection,
        )
        injection.setattr(lockout_sql, "_replace_member_in_tx", replace_then_fail)
        injection.setattr(lockout_sql, "_insert_evidence_in_tx", insert_then_fail)
        with pytest.raises(RuntimeError) as caught:
            await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
        assert caught.value is primary
    failed_original = _require_one_finish_original(custody, start, "rolled_back")
    assert checkpoint and checkpoint["snapshot"] != before
    assert checkpoint["final_grant"][0] == utc_storage(case.clock.now())
    assert checkpoint["recovery_challenge"] == utc_storage(case.clock.now())
    assert checkpoint["epoch"] == 1 and checkpoint["replacement_count"] == 0
    assert checkpoint["receipt_count"] == int(boundary == "receipt_insert")
    if boundary != "receipt_insert":
        assert seen[boundary] == expected[boundary] and writes[boundary] > 0
    assert case.replacement_insert_calls == 0 and case.factor_validation_calls == 2
    # No observer opens until the failed exact original is fully released.
    assert await _canonical_await(case.factory, case.snapshot()) == before
    assert await _preservation_observation(case) == controls
    assert await _canonical_await(case.factory, case.canonical_counts()) == (0, 0, 1)
    final_grant = await _canonical_await(
        case.factory,
        _canonical_sql(
            case.factory,
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT consumed_at,revoked_at FROM authentication_grants WHERE id=?",
                    (str(case.run.recovery_grant_id),),
                ).one()
            ),
        ),
    )
    assert final_grant == (None, None)
    # Same durable run/factors/candidate; no new reservation, factor verification
    # producer, recovery code, presence receipt, fake receipt or compensating SQL.
    start = len(custody["originals"])
    result = await _canonical_await(case.factory, case.committer.finish(case.run_id, case.proof))
    retried_original = _require_one_finish_original(custody, start, "committed")
    assert retried_original is not failed_original
    assert result.state == "replacement_committed" and result.revision == 4
    await _canonical_await(
        case.factory, _require_committed_preservation(case, controls, dict(before))
    )
    assert case.factor_validation_calls == 4 and case.replacement_insert_calls == 1
