from __future__ import annotations

from contextlib import suppress
from datetime import datetime
from typing import Protocol
from uuid import UUID, uuid4

from tuntun_contracts.audit import AuditDraft
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutUnitOfWork,
    OwnerLockoutUnitOfWorkFactory,
)
from tuntun_core.services.auth.owner_lockout_proof import (
    OwnerLockoutFinishProofVerifier,
    OwnerLockoutProofScope,
    RecoveryRequestProof,
)
from tuntun_core.services.auth.owner_lockout_records import (
    MAX_GENERATION,
    OwnerLockoutRun,
    OwnerLockoutRunView,
    PrivateCommitmentsPort,
    RetirementReceipt,
    require_pending_finish_time,
)


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class AuditPort(Protocol):
    async def append(self, uow: OwnerLockoutUnitOfWork, draft: AuditDraft) -> object: ...


def _note(primary: BaseException, message: str) -> None:
    with suppress(BaseException):
        BaseException.add_note(primary, message)


class OwnerLockoutReplacementCommitter:
    def __init__(
        self,
        factory: OwnerLockoutUnitOfWorkFactory,
        clock: ClockPort,
        authority: ClosedEnrollmentAuthority,
        authentication: LocalAuthenticationService,
        proofs: OwnerLockoutFinishProofVerifier,
        audit: AuditPort,
        audit_commitments: PrivateCommitmentsPort,
    ) -> None:
        if not callable(factory) or not callable(getattr(clock, "now", None)):
            raise TypeError("owner_lockout_factory_and_clock_required")
        if type(authentication) is not LocalAuthenticationService:
            raise TypeError("owner_lockout_local_authentication_required")
        if type(proofs) is not OwnerLockoutFinishProofVerifier:
            raise TypeError("owner_lockout_exact_proof_verifier_required")
        if not callable(getattr(audit, "append", None)):
            raise TypeError("owner_lockout_audit_required")
        if not callable(getattr(audit_commitments, "commit_private", None)):
            raise TypeError("owner_lockout_audit_commitments_required")
        authority.require_uow_factory(factory)
        authentication.require_uow_factory(factory)
        self._factory, self._clock, self._authority = factory, clock, authority
        self._authentication, self._proofs = authentication, proofs
        self._audit, self._audit_commitments = audit, audit_commitments

    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._factory:
            raise TypeError("owner_lockout_factory_mismatch")

    def _replacement_audit(
        self,
        run: OwnerLockoutRun,
        receipt: RetirementReceipt,
        now: datetime,
    ) -> AuditDraft:
        body = canonical_mapping_bytes(
            {
                "schema_version": "tuntun.owner-lockout.replacement-audit.v1",
                "run_id": str(run.run_id),
                "receipt_id": receipt.receipt_id,
                "candidate_id": run.reservation.reserved_credential_id,
                "generation_before": run.reservation.recovery_generation_before,
                "generation_after": run.reservation.recovery_generation_after,
                "retired_member_count": len(receipt.before),
            }
        )
        return AuditDraft(
            event_id=uuid4(),
            occurred_at=now,
            actor_pseudonym=f"subject:{run.scope.owner_subject_id}",
            action_code="auth.owner_lockout.replacement_committed",
            outcome="allow",
            reason_code="owner_lockout_recovery",
            correlation_id=run.run_id,
            payload_commitment=self._audit_commitments.commit_private(
                "auth.owner-lockout.audit.v1",
                body,
            ),
        )

    async def _mutate(
        self,
        uow: OwnerLockoutUnitOfWork,
        run: OwnerLockoutRun,
        now: datetime,
    ) -> OwnerLockoutRunView:
        if run.state != "factors_consumed" or run.binding is None or run.candidate is None:
            raise PermissionError("owner_lockout_factors_required")
        repository = uow.owner_lockout
        challenge = await repository.require_factors_and_challenge_in_uow(run, now=now)
        snapshot = await repository.require_exact_prior_authority_in_uow(run, now=now)
        for member in snapshot.before:
            if member.kind in {"webauthn_credentials", "admin_sessions"} and (
                type(member.authority_version) is not int
                or member.authority_version >= MAX_GENERATION
            ):
                raise PermissionError("owner_lockout_authority_version_overflow")
        await repository.require_no_inflight_owner_claims_in_uow(run.scope)
        auth = await self._authentication.consume_in_uow(uow, run.recovery_grant_id, run.binding)
        if (
            auth.assurance is not AssuranceLevel.RECOVERY_VERIFIED
            or auth.assurance_source != "recovery"
        ):
            raise PermissionError("owner_lockout_recovery_authority_required")
        # The real authentication service sampled its own clock during consume.
        # Never predate that durable consumption, and never extend an original
        # deadline after an awaited factor/claim check. A denial rolls it back.
        now = self._clock.now()
        require_pending_finish_time(run, now, consumed_at=auth.consumed_at)
        consumed = await uow.webauthn_challenges.consume_by_challenge_hash_in_uow(
            "owner_recovery",
            challenge.challenge_sha256,
            now=now,
        )
        if consumed.id != challenge.id:
            raise PermissionError("owner_lockout_challenge_consume_mismatch")
        receipt = await repository.retire_prior_owner_authority_in_uow(
            run,
            snapshot,
            now=now,
            recovery_consumed_at=auth.consumed_at,
        )
        await uow.webauthn_credentials.insert_in_uow(
            run.candidate.canonical_record(run.reservation, now),
        )
        await repository.advance_recovery_generation_in_uow(
            run.scope,
            expected=run.recovery_generation_before,
        )
        audit = self._replacement_audit(run, receipt, now)
        view = await repository.record_replacement_in_uow(run, receipt, audit.event_id, now=now)
        await self._audit.append(uow, audit)
        await repository.require_immediate_postconditions_in_uow(
            await repository.load_in_uow(run.run_id),
        )
        return view

    async def _readback(
        self,
        lease: ClosedEnrollmentLease,
        before: OwnerLockoutRun,
        authenticated_proof_scope: OwnerLockoutProofScope,
        primary: BaseException,
        original_state: str,
    ) -> OwnerLockoutRunView:
        readback: OwnerLockoutUnitOfWork | None = None
        observed: OwnerLockoutRun | None = None
        view: OwnerLockoutRunView | None = None
        failure: BaseException | None = None
        try:
            allocated = self._factory()
            lease.bind_original(allocated)  # strongly retained before any entry
            readback = allocated  # only a bound original may enter/close
            await readback.__aenter__()
            observed = await readback.owner_lockout.load_in_uow(before.run_id)
            if observed.finish_proof_scope() != authenticated_proof_scope:
                raise PermissionError("owner_lockout_readback_intent_mismatch")
            await lease.require_scope_in_uow(readback, observed.scope)
            committed = observed.state in {"replacement_committed", "replacement_login_verified"}
            await readback.owner_lockout.require_current_scope_in_uow(observed, committed=committed)
            if committed:
                view = await readback.owner_lockout.require_committed_effects_in_uow(observed)
            elif observed != before:
                raise PermissionError("owner_lockout_readback_pending_changed")
        except BaseException as error:
            failure = error
        if readback is None:
            # Allocation/bind failed before any native entry. Do not replace the
            # original commit/cancel primary with this secondary setup failure.
            _note(primary, "owner_lockout_readback_setup_unresolved")
            if failure is not None:
                _note(primary, f"readback setup diagnostic: {type(failure).__name__}")
            raise primary.with_traceback(primary.__traceback__)
        failure = await lease.close_original(readback, failure)
        outcome = readback.transaction_outcome
        if (
            failure is not None
            or not readback.terminal_release_complete
            or outcome is None
            or not outcome.exit_complete
            or outcome.state != "rolled_back"
        ):
            _note(primary, "owner_lockout_readback_unresolved")
            if failure is not None:
                _note(primary, f"readback diagnostic: {type(failure).__name__}")
            raise primary.with_traceback(primary.__traceback__)
        if view is not None:
            return view
        if original_state == "rolled_back" and observed == before:
            _note(primary, "owner_lockout_exact_rollback_observed; retry keeps original deadlines")
        else:
            _note(primary, "owner_lockout_commit_unresolved; no replacement or retry was attempted")
        raise primary.with_traceback(primary.__traceback__)

    async def finish(self, run_id: UUID, proof: RecoveryRequestProof) -> OwnerLockoutRunView:
        if type(run_id) is not UUID or run_id.int == 0 or type(proof) is not RecoveryRequestProof:
            raise TypeError("owner_lockout_exact_finish_input_required")
        with self._authority.acquire() as lease:
            original = self._factory()
            lease.bind_original(original)
            primary: BaseException | None = None
            before: OwnerLockoutRun | None = None
            proof_scope: OwnerLockoutProofScope | None = None
            view: OwnerLockoutRunView | None = None
            commit_attempted = False
            try:
                await original.__aenter__()
                now = self._clock.now()  # only after actual writer entry
                before = await original.owner_lockout.load_in_uow(run_id)
                candidate_scope = before.finish_proof_scope()
                self._proofs.require_finish(candidate_scope, proof, now=now)
                proof_scope = candidate_scope  # retained only after successful authentication
                await lease.require_scope_in_uow(original, before.scope)
                committed = before.state in {"replacement_committed", "replacement_login_verified"}
                await original.owner_lockout.require_current_scope_in_uow(
                    before, committed=committed
                )
                if committed:
                    view = await original.owner_lockout.require_committed_effects_in_uow(before)
                else:
                    # Signed-file/context checks may await; sample again before
                    # the pending-only ceremony deadline checks and first effect.
                    view = await self._mutate(original, before, self._clock.now())
                    commit_attempted = True
                    await original.commit()
            except BaseException as error:
                primary = error
            primary = await lease.close_original(original, primary)
            outcome = original.transaction_outcome
            if (
                not original.terminal_release_complete
                or outcome is None
                or not outcome.exit_complete
            ):
                if primary is None:
                    primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
                raise primary.with_traceback(primary.__traceback__)
            expected_outcome = "committed" if commit_attempted else "rolled_back"
            if primary is None and outcome.state != expected_outcome:
                primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
            if primary is None:
                if view is None:
                    raise RuntimeError("owner_lockout_result_missing")
                return view
            if commit_attempted and before is not None and proof_scope is not None:
                return await self._readback(lease, before, proof_scope, primary, outcome.state)
            raise primary.with_traceback(primary.__traceback__)
