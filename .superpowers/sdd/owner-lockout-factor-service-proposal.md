# Factor recorder: concrete RecoveryService delta

2026-09-24; source-only proposal for ROOT. Only this Markdown is authored. No Python changes/imports/runtime/tests, Git, installation, network, installed data/native authentication or cleanup. Apply with `owner-lockout-factor-recorder-repository-proposal.md`; its two repository methods are prerequisites. This preserves the current temporal implementation in `recovery.py`, including ordinary recovery's post-presence issuance time and final three-factor expiry check.

One additional actual-source issue must be covered: public `LocalPresenceService.verify` calls `_record_denial` on failure, and that method opens its own implicit original (`local_presence.py:814`). The scoped caller cannot invoke that unbound denial writer while holding the installation lease. The narrow extraction below preserves the real signature verifier and denial event, but lets RecoveryService own this one denial original. ROOT explicitly accepted this extraction; no generic lifecycle framework or second verifier is introduced.

## Recovery imports and constructor

Add to `apps/core/src/tuntun_core/services/auth/recovery.py`:

```python
from contextlib import suppress
from typing import Literal

from tuntun_core.services.auth.owner_lockout_ports import (
    ClosedEnrollmentAuthority,
    ClosedEnrollmentLease,
    OwnerLockoutRepositoryPort,
    OwnerLockoutUnitOfWork,
)
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRun,
    require_pending_finish_time,
)
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork
```

Merge imports normally with the existing `typing` and `identity_uow` imports. Add keyword-only `owner_lockout_authority: ClosedEnrollmentAuthority | None = None` after `audit_key_id`. After existing dependency validation and before assigning fields, add:

```python
        if owner_lockout_authority is not None:
            owner_lockout_authority.require_uow_factory(uow_factory)
            authentication.require_uow_factory(uow_factory)
            presence.require_uow_factory(uow_factory)
```

Assign `self._owner_lockout_authority = owner_lockout_authority` with the existing fields. These extra identity checks apply to opted-in composition; existing ordinary constructors remain valid. Do not import the SQL repository or deploy adapter: the repository already imports recovery audit helpers.

## Replace consume and preflight; add the scoped orchestration

The code below replaces only existing `consume` and `_preflight` and adds the named private methods. Keep `_verify_recovery_code` and all existing module-level factor/SQL/audit helpers unchanged. The shared `_produce_in_uow` is the existing production body moved once; it neither creates an original nor commits.

```python
    async def consume(
        self,
        pin_grant_id: UUID,
        recovery_code: str,
        presence_receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        *,
        owner_lockout_run_id: UUID | None = None,
    ) -> AuthGrant:
        if type(pin_grant_id) is not UUID:
            raise TypeError("PIN grant id must be an exact UUID")
        binding = _require_recovery_binding(binding)
        if type(recovery_code) is not str:
            raise ValueError("recovery code must be text")
        if binding.action_name == "credential.owner_lockout.replace":
            if type(owner_lockout_run_id) is not UUID or owner_lockout_run_id.int == 0:
                raise PermissionError("owner_lockout_run_required")
            authority = self._owner_lockout_authority
            if authority is None:
                raise PermissionError("owner_lockout_authority_required")
            return await self._consume_lockout(
                authority, owner_lockout_run_id, pin_grant_id,
                recovery_code, presence_receipt, binding,
            )
        if owner_lockout_run_id is not None:
            raise PermissionError("owner_lockout_factor_binding_required")

        candidates = await self._preflight(pin_grant_id, binding)
        match = await self._verify_recovery_code(candidates, recovery_code)
        verified_presence = await self._presence.verify(presence_receipt, binding)
        async with self._uow_factory() as uow:
            grant = await self._produce_in_uow(
                uow, pin_grant_id, match, verified_presence, binding,
            )
            await uow.commit()
            return grant
        raise RuntimeError("recovery_transaction_incomplete")

    async def _preflight_in_uow(
        self,
        uow: IdentityUnitOfWork,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
        _require_pin_context(context)
        return await uow.run_sync(
            lambda tx: _active_recovery_candidates(
                self._authentication, tx, binding=binding, now=self._clock.now(),
            )
        )

    async def _preflight(
        self,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        async with self._uow_factory() as uow:
            try:
                candidates = await self._preflight_in_uow(uow, pin_grant_id, binding)
            finally:
                await uow.rollback()
        if not candidates:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return candidates

    async def _require_lockout_target(
        self,
        original: OwnerLockoutUnitOfWork,
        lease: ClosedEnrollmentLease,
        run_id: UUID,
        binding: ActionBinding,
    ) -> OwnerLockoutRun:
        repository = getattr(original, "owner_lockout", None)
        if any(
            not callable(getattr(repository, name, None))
            for name in (
                "load_in_uow", "require_factor_target_in_uow", "record_factors_in_uow",
            )
        ):
            raise PermissionError("owner_lockout_recorder_required")
        repository = cast(OwnerLockoutRepositoryPort, repository)
        observed = await repository.load_in_uow(run_id)
        await lease.require_scope_in_uow(original, observed.scope)
        target = await repository.require_factor_target_in_uow(
            run_id, binding, now=self._clock.now(),
        )
        if target != observed:
            raise PermissionError("owner_lockout_run_changed")
        return target

    async def _close_lockout_original(
        self,
        lease: ClosedEnrollmentLease,
        original: OwnerLockoutUnitOfWork,
        primary: BaseException | None,
        *,
        expected: Literal["committed", "rolled_back"],
    ) -> None:
        # Only this recovery path's exact originals use this small terminal check.
        # The existing lease performs bounded close/retention/quarantine.
        primary = await lease.close_original(original, primary)
        outcome = original.transaction_outcome
        if (
            not original.terminal_release_complete
            or outcome is None
            or not outcome.exit_complete
        ):
            if primary is None:
                primary = RuntimeError("owner_lockout_original_cleanup_incomplete")
        elif primary is None and outcome.state != expected:
            primary = RuntimeError("owner_lockout_terminal_outcome_unresolved")
        if primary is not None:
            raise primary.with_traceback(primary.__traceback__)

    async def _lockout_preflight(
        self,
        lease: ClosedEnrollmentLease,
        run_id: UUID,
        pin_grant_id: UUID,
        binding: ActionBinding,
    ) -> tuple[_RecoveryCandidate, ...]:
        original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
        lease.bind_original(original)  # Retain before the first native await.
        primary: BaseException | None = None
        candidates: tuple[_RecoveryCandidate, ...] | None = None
        try:
            await original.__aenter__()
            await self._require_lockout_target(original, lease, run_id, binding)
            candidates = await self._preflight_in_uow(original, pin_grant_id, binding)
            await original.rollback()
        except BaseException as error:
            primary = error
        await self._close_lockout_original(
            lease, original, primary, expected="rolled_back",
        )
        if candidates is None:
            raise RuntimeError("recovery_transaction_incomplete")
        if not candidates:
            raise PermissionError("recovery_code_consumed_or_invalid")
        return candidates

    async def _record_lockout_presence_denial(
        self,
        lease: ClosedEnrollmentLease,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        denial: PermissionError,
    ) -> None:
        # A denial audit is the existing required event, not a factor mutation.
        # Preserve the verification denial if allocation, append, commit or close fails.
        try:
            original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
            lease.bind_original(original)
        except BaseException as audit_error:
            with suppress(BaseException):
                BaseException.add_note(
                    denial,
                    "local presence denial audit failed: " + type(audit_error).__name__,
                )
            raise denial.with_traceback(denial.__traceback__) from audit_error
        primary: BaseException | None = None
        try:
            await original.__aenter__()
            await self._presence._append_verification_denial_in_uow(
                original, receipt, binding, str(denial),
            )
            await original.commit()
        except BaseException as audit_error:
            primary = audit_error
        try:
            await self._close_lockout_original(
                lease, original, primary, expected="committed",
            )
        except BaseException as audit_error:
            with suppress(BaseException):
                BaseException.add_note(
                    denial,
                    "local presence denial audit failed: " + type(audit_error).__name__,
                )
            raise denial.with_traceback(denial.__traceback__) from audit_error

    async def _consume_lockout(
        self,
        authority: ClosedEnrollmentAuthority,
        run_id: UUID,
        pin_grant_id: UUID,
        recovery_code: str,
        presence_receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> AuthGrant:
        with authority.acquire() as lease:
            candidates = await self._lockout_preflight(
                lease, run_id, pin_grant_id, binding,
            )
            # The preflight original is fully rolled back/released before KDF/signature work.
            match = await self._verify_recovery_code(candidates, recovery_code)
            try:
                verified_presence = self._presence._verify_receipt_without_denial_audit(
                    presence_receipt, binding,
                )
            except PermissionError as denial:
                await self._record_lockout_presence_denial(
                    lease, presence_receipt, binding, denial,
                )
                raise

            original = cast(OwnerLockoutUnitOfWork, self._uow_factory())
            lease.bind_original(original)
            primary: BaseException | None = None
            grant: AuthGrant | None = None
            try:
                await original.__aenter__()
                run = await self._require_lockout_target(original, lease, run_id, binding)
                grant = await self._produce_in_uow(
                    original, pin_grant_id, match, verified_presence, binding,
                    lockout_run=run,
                )
                await original.commit()
            except BaseException as error:
                primary = error
            await self._close_lockout_original(
                lease, original, primary, expected="committed",
            )
            if grant is None:
                raise RuntimeError("recovery_transaction_incomplete")
            return grant

    async def _produce_in_uow(
        self,
        uow: IdentityUnitOfWork,
        pin_grant_id: UUID,
        match: _RecoveryMatch,
        verified_presence: LocalPresenceReceipt,
        binding: ActionBinding,
        *,
        lockout_run: OwnerLockoutRun | None = None,
    ) -> AuthGrant:
        if lockout_run is not None:
            # Current signed scope and target were checked after this writer entered.
            now = self._clock.now()
            context = await self._authentication._consume_in_uow_at(
                uow, pin_grant_id, binding, now=now,
            )
            _require_pin_context(context)
            await self._presence._consume_verified_in_uow_at(uow, verified_presence, now=now)
        else:
            context = await self._authentication.consume_in_uow(uow, pin_grant_id, binding)
            _require_pin_context(context)
            await self._presence.consume_verified_in_uow(uow, verified_presence)
            # Preserve ordinary recovery's actual post-presence issuance time.
            now = self._clock.now()
        final = await uow.run_sync(
            lambda tx: _require_exact_active_recovery_candidate(
                self._authentication, tx, candidate=match.candidate, binding=binding, now=now,
            )
        )
        if final != match.candidate:
            raise PermissionError("recovery_code_consumed_or_invalid")
        challenge_binding_hmac_key_id, challenge_binding_hmac = (
            self._authentication.binding_hmac_material(binding)
        )
        issued = await uow.run_sync(
            lambda tx: _consume_code_and_issue_recovery_grant(
                tx,
                authentication=self._authentication,
                candidate=match.candidate,
                binding=binding,
                challenge_binding_hmac_key_id=challenge_binding_hmac_key_id,
                challenge_binding_hmac=challenge_binding_hmac,
                now=now,
            )
        )
        code_audit = _recovery_audit_draft(
            "auth.recovery.code_consumed",
            "recovery_code_consumed",
            binding,
            now,
            audit_root=self._audit_root,
            audit_key_id=self._audit_key_id,
            correlation_id=match.candidate.credential.credential_id,
            binding_hmac_key_id=challenge_binding_hmac_key_id,
            binding_hmac=challenge_binding_hmac,
            payload={
                "credential_id": str(match.candidate.credential.credential_id),
                "credential_version": match.candidate.version,
                "owner_generation": match.candidate.owner_generation,
                "profile_version": match.candidate.profile_version,
            },
        )
        await self._audit.append(uow, code_audit)
        grant_audit = _recovery_audit_draft(
            "auth.recovery.grant_issued",
            "recovery_grant_issued",
            binding,
            now,
            audit_root=self._audit_root,
            audit_key_id=self._audit_key_id,
            correlation_id=issued.grant.grant_id,
            binding_hmac_key_id=challenge_binding_hmac_key_id,
            binding_hmac=challenge_binding_hmac,
            payload={
                "challenge_id": str(issued.challenge_id),
                "expires_at": utc_storage(issued.grant.expires_at),
                "grant_id": str(issued.grant.grant_id),
            },
        )
        await self._audit.append(uow, grant_audit)
        pin_expires_at = await uow.run_sync(
            lambda tx: _consumed_pin_expiry_in_tx(tx, pin_grant_id, context.consumed_at)
        )
        # Preserve existing post-audit denial precedence before invoking the recorder.
        observed_at = self._clock.now()
        _require_recovery_factor_time(
            observed_at,
            consumed_at=now,
            pin_expires_at=pin_expires_at,
            presence_expires_at=verified_presence.expires_at,
            grant_expires_at=issued.grant.expires_at,
        )
        if lockout_run is not None:
            recorded = await cast(OwnerLockoutUnitOfWork, uow).owner_lockout.record_factors_in_uow(
                lockout_run,
                pin_grant_id=pin_grant_id,
                presence_receipt_id=verified_presence.receipt_id,
                recovery_grant_id=issued.grant.grant_id,
                code_consumed_audit_event_id=code_audit.event_id,
                grant_issued_audit_event_id=grant_audit.event_id,
                consumed_at=now,
                now=observed_at,
            )
            # Recorder awaits may cross any deadline. No redundant SQL expiry read.
            final_now = self._clock.now()
            _require_recovery_factor_time(
                final_now,
                consumed_at=now,
                pin_expires_at=pin_expires_at,
                presence_expires_at=verified_presence.expires_at,
                grant_expires_at=issued.grant.expires_at,
            )
            if utc_storage(final_now) < recorded.updated_at:
                raise PermissionError("recovery_transaction_clock_regressed")
            require_pending_finish_time(recorded, final_now, consumed_at=now)
        # No further awaited operation here; the caller's next await is its commit.
        return issued.grant
```

Add this pure module-level helper immediately before the unchanged `_consumed_pin_expiry_in_tx`. It is the current four checks extracted without changing order or error strings:

```python
def _require_recovery_factor_time(
    now: datetime,
    *,
    consumed_at: datetime,
    pin_expires_at: datetime,
    presence_expires_at: datetime,
    grant_expires_at: datetime,
) -> None:
    if now < consumed_at:
        raise PermissionError("recovery_transaction_clock_regressed")
    if now >= pin_expires_at:
        raise PermissionError("auth_grant_expired")
    if now >= presence_expires_at:
        raise PermissionError("local_presence_receipt_expired")
    if now >= grant_expires_at:
        raise PermissionError("recovery_grant_expired")
```

The exact existing PIN expiry query remains unchanged and is read once after actual audits. The fresh pre-recorder check preserves the existing +61/+121/−1 audit-shift denial precedence instead of allowing the recorder to replace it with its own deadline error. Ordinary recovery performs its original one post-audit time sample and guard. Scoped recovery checks again after recorder awaits using the same authenticated writer's expiry, then runs `require_pending_finish_time` against the real returned `factors_consumed` run. That helper is deliberately not used for candidate-only preflight. It checks original run/candidate/grant deadlines and consumption lower bounds. No deadline or V1 field is widened. The extra comparison against `recorded.updated_at` catches regression behind the recorder observation, not just behind common consumption time.

## Minimal LocalPresenceService extraction

In `apps/core/src/tuntun_core/services/auth/local_presence.py`, add this factory check beside `uow_factory`; it opens no original:

```python
    def require_uow_factory(self, factory: object) -> None:
        if factory is not self._uow_factory:
            raise TypeError("owner_lockout_presence_factory_mismatch")
```

Replace only `verify` and add the two helpers below. Keep `_record_denial`, `_consume_verified_in_uow_at`, `_audit_draft`, signing and issuer code unchanged. The helper contains the existing real verification body verbatim in meaning; valid verification never opens a UoW.

```python
    def _verify_receipt_without_denial_audit(
        self,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> LocalPresenceReceipt:
        receipt = _require_presence_receipt(receipt)
        binding = _require_presence_binding(binding)
        try:
            self._bindings.require_exact(receipt.binding, binding)
        except PermissionError as error:
            raise PermissionError("local_presence_binding_mismatch") from error
        if (
            receipt.household_id != binding.household_id
            or receipt.subject_id != binding.subject_id
            or receipt.purpose_id != LOCAL_PRESENCE_PURPOSE_ID
            or receipt.issued_at >= receipt.expires_at
        ):
            raise PermissionError("local_presence_binding_mismatch")
        now = _require_aware_time(self._clock.now(), "local presence verify clock")
        if receipt.expires_at <= now:
            raise PermissionError("local_presence_receipt_expired")
        payload_json = _payload_for_receipt(receipt)
        if not self._authority.verify(
            key_id=receipt.key_id,
            purpose_id=receipt.purpose_id,
            payload_json=payload_json,
            signature=receipt.signature,
        ):
            raise PermissionError("local_presence_signature_invalid")
        return receipt

    async def verify(
        self,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
    ) -> LocalPresenceReceipt:
        # Keep malformed input validation outside the audited-denial try, as today.
        receipt = _require_presence_receipt(receipt)
        binding = _require_presence_binding(binding)
        try:
            return self._verify_receipt_without_denial_audit(receipt, binding)
        except PermissionError as error:
            await self._record_denial(
                "auth.local_presence.verify_denied",
                str(error),
                receipt.binding,
                correlation_id=receipt.receipt_id,
                payload={
                    "receipt_id": str(receipt.receipt_id),
                    "supplied_action_name": binding.action_name,
                },
            )
            raise

    async def _append_verification_denial_in_uow(
        self,
        uow: IdentityUnitOfWork,
        receipt: LocalPresenceReceipt,
        binding: ActionBinding,
        reason_code: str,
    ) -> None:
        await self._audit.append(
            uow,
            self._audit_draft(
                "auth.local_presence.verify_denied",
                "deny",
                reason_code,
                receipt.binding,
                correlation_id=receipt.receipt_id,
                payload={
                    "receipt_id": str(receipt.receipt_id),
                    "supplied_action_name": binding.action_name,
                },
            ),
        )
```

The scoped denial path retains the original verification error and reports an audit/close error as its cause plus a scalar diagnostic note, matching ordinary denial's semantic outcome without surrendering exact-original custody. `_close_lockout_original` preserves audit cancellation/error during actual closure; the enclosing denial path then retains that failure as the original verification denial's cause. Ordinary `verify` retains its existing `_record_denial` behavior and no new input/authority mode.

## Review and finite seam notes

- Preflight and final target checks occur before their PIN consumption; run/authority/action omission and other-action run IDs deny before crypto. Missing facade is checked after exact original entry but before PIN consumption/KDF/signature verification. Full binding equality comes from the repository target reader, not the action-name dispatch alone.
- Allocation/bind precede every scoped native entry, including the denial audit; `lease.close_original` owns retries/quarantine. Preflight terminal success is required before KDF or another original. Final grant returns only after committed outcome and complete original release. A commit/cancellation error is propagated after closure; this proposal performs no automatic retry, second code consumption or invented readback authorization.
- Retain the existing fixed/advancing-time ordinary recovery regressions. For the new path, the exact late-time seam is `record_factors_in_uow` returning after its final CAS await: advance the clock there and prove the final check rolls back producer/audit/run effects. The new denial-custody seam is `_append_verification_denial_in_uow` after genuine signature rejection: inject append failure or cancellation, and separately hold/fail the exact original's close using existing accepted custody machinery; verify no unbound original/observer, preserved denial and audit cause, correct terminal release or quarantine, and no factor writer allocation. These are concrete seams for the already-planned bounded cases, not an expanded matrix.
- Only one producer body, one KDF path and one actual signature-verifier body exist. The small recovery-only close check invokes the existing lease protocol; it does not introduce a generic callback runner, resource registry, cleanup subsystem or native adapter dependency.
- The repository counterpart must remain strict about frozen prior authority, actual audit rows and the common time. Existing fixture calls for the dedicated action must opt into the authority/run keyword and remove their post-commit factor SQL repair; ordinary fixture calls remain unchanged. No installed/public exposure or Task4 completion is claimed.
