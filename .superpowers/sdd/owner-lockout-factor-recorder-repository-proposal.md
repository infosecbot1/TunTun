# Factor recorder: concrete repository/port proposal

Source-only proposal, 2026-09-24, for ROOT implementation. Only the repository/port half is specified here. No Python file was changed, imported, compiled or executed. This follows `owner-lockout-factor-recorder-source-proposal.md`; RecoveryService lifecycle, private time helpers and installed/public composition remain outside this document.

Current source supports this without a factual contract blocker. In particular, `OwnerLockoutChallengeVerifier.require_pending` (`services/auth/owner_lockout_challenge.py:43`) requires a candidate and exact binding, but does not require factor evidence or `factors_consumed`. Therefore its existing implementation can be reused before factors. `require_pending_finish_time` (`owner_lockout_records.py:740`) does require `factors_consumed`; do not call it against the candidate-only target or synthesize factor evidence to satisfy it.

The exact durable transition remains `candidate_verified` revision 2 → `factors_consumed` revision 3. No record/schema/migration changes, second verifier, transaction creation, commit, lease acquisition, or reverse adapter import are proposed. Line anchors refer to the source read for this proposal and may move when ROOT edits preceding code.

## Imports and port signatures

In `apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py`, extend the existing contracts import to:

```python
from tuntun_contracts.actions import ActionBinding, ActionReceipt
```

Add these methods immediately after `load_in_uow` in `OwnerLockoutRepositoryPort`:

```python
    async def require_factor_target_in_uow(
        self,
        run_id: UUID,
        binding: ActionBinding,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...

    async def record_factors_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        pin_grant_id: UUID,
        presence_receipt_id: UUID,
        recovery_grant_id: UUID,
        code_consumed_audit_event_id: UUID,
        grant_issued_audit_event_id: UUID,
        consumed_at: datetime,
        now: datetime,
    ) -> OwnerLockoutRun: ...
```

In `apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py`, add only:

```python
from tuntun_contracts.actions import ActionBinding
```

The repository already imports every other name used below: `UUID`, `datetime`, `base64`, `canonical_bytes`, `OwnerLockoutRun`, `OwnerLockoutFactorEvidenceV1`, `parse_run_columns`, `run_columns`, `utc_storage`, `require_pending_finish_time` and `WebAuthnChallengeRecord`. The port imports no adapter. The adapter retains its existing import of `_recovery_audit_draft`; nothing creates an import in the opposite direction.

## Exact reusable candidate/challenge split

Replace the existing `require_factors_and_challenge_in_uow` body at `owner_lockout_repositories.py:979` with the following two methods. The original factor/readback checks remain in the public finish method. The private helper consists of the existing candidate, challenge and collision logic, so both callers execute precisely that logic.

```python
    async def _require_candidate_and_challenge_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        candidate = run.candidate
        if candidate is None or run.binding is None:
            raise PermissionError("owner_lockout_candidate_required")
        challenge = await self._uow.webauthn_challenges.find_open_by_challenge_hash_in_uow(
            "owner_recovery",
            bytes.fromhex(candidate.registration_challenge_sha256),
            now=now,
        )
        self._challenges.require_pending(challenge, run, self._authenticator, now=now)
        collisions = await self._uow.run_sync(
            lambda tx: tuple(
                tuple(row)
                for row in tx.exec_driver_sql(
                    "SELECT id FROM webauthn_credentials WHERE id=? OR credential_id_sha256=? "
                    "OR credential_id_bytes=? OR public_key_cose=? LIMIT 2",
                    (
                        run.reservation.reserved_credential_id,
                        bytes.fromhex(candidate.credential_id_sha256),
                        base64.b64decode(candidate.credential_id_bytes_b64),
                        base64.b64decode(candidate.public_key_cose_b64),
                    ),
                ).fetchall()
            )
        )
        if collisions:
            raise PermissionError("owner_lockout_replacement_credential_collision")
        return challenge

    async def require_factors_and_challenge_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        require_pending_finish_time(run, now)
        rows = await self._factor_rows(run)
        if (
            rows["pin"]["revoked_at"] is not None
            or rows["recovery"]["revoked_at"] is not None
            or rows["recovery"]["consumed_at"] is not None
        ):
            raise PermissionError("owner_lockout_factor_authority_retired")
        return await self._require_candidate_and_challenge_in_uow(run, now=now)
```

`require_pending_finish_time` already rejects a missing candidate with `owner_lockout_factors_required`, so removing that public method's redundant candidate check preserves its actual missing-factor behavior. The helper's candidate-specific error is reachable from the new candidate path if incorrectly called internally. Do not weaken the global credential ID/public-key collision query to household-only or active-only scope.

## Candidate-only target method

Add this method to the same bound repository. Its `load_in_uow` authenticates the complete run, snapshot and phase links, including the dedicated action, parameter commitment, installation identifiers, candidate/reservation link, and absence of inconsistent replacement/qualification evidence. The explicit binding comparison then checks the entire supplied `ActionBinding`, not a selected subset.

```python
    async def require_factor_target_in_uow(
        self,
        run_id: UUID,
        binding: ActionBinding,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(binding) is not ActionBinding:
            raise TypeError("owner_lockout_exact_factor_binding_required")
        timestamp = utc_storage(now)
        run = await self.load_in_uow(run_id)
        candidate = run.candidate
        if (
            run.state != "candidate_verified"
            or run.revision != 2
            or candidate is None
            or run.binding is None
            or run.factors is not None
            or run.replacement is not None
            or run.closed_at is not None
            or run.close_reason is not None
        ):
            raise PermissionError("owner_lockout_factor_target_required")
        if run.binding != binding:
            raise PermissionError("owner_lockout_factor_binding_mismatch")
        if (
            not run.reservation.created_at <= timestamp < run.reservation.expires_at
            or not candidate.verified_at <= timestamp < candidate.expires_at
            or timestamp < run.updated_at
        ):
            raise PermissionError("owner_lockout_original_deadline_elapsed")
        await self.require_current_scope_in_uow(run, committed=False)
        await self._require_candidate_and_challenge_in_uow(run, now=now)
        return run
```

`load_in_uow` itself validates an exact nonzero UUID run ID. `utc_storage` validates an exact timezone-aware `datetime`; canonical UTC strings can then be compared lexicographically. The `run.updated_at` guard also refuses a clock moving behind the authenticated candidate-phase record. `require_current_scope_in_uow` rechecks actual owner/profile/subject authority and the exact frozen recovery generation, including missing-epoch/overflow denial (`owner_lockout_repositories.py:1210`).

This repository method validates the database scope. The already-specified enclosing service must separately validate the current signed installation/enrollment scope through its retained lease. No repository method acquires or releases that lease.

## Same-writer factor recorder

Add the following complete method to the repository. The service passes only the actual PIN/presence/new recovery grant identifiers, actual two appended draft IDs, common lockout consumption time, and its fresh recorder observation time. Record fields derived from SQL are not caller arguments.

```python
    async def record_factors_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        pin_grant_id: UUID,
        presence_receipt_id: UUID,
        recovery_grant_id: UUID,
        code_consumed_audit_event_id: UUID,
        grant_issued_audit_event_id: UUID,
        consumed_at: datetime,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(run) is not OwnerLockoutRun or run.binding is None:
            raise TypeError("owner_lockout_exact_factor_run_required")
        identifiers = (
            pin_grant_id,
            presence_receipt_id,
            recovery_grant_id,
            code_consumed_audit_event_id,
            grant_issued_audit_event_id,
        )
        if any(type(value) is not UUID or value.int == 0 for value in identifiers):
            raise TypeError("owner_lockout_exact_factor_identifiers_required")
        consumed_timestamp = utc_storage(consumed_at)
        timestamp = utc_storage(now)
        if not run.updated_at <= consumed_timestamp <= timestamp:
            raise PermissionError("owner_lockout_factor_time_invalid")

        current = await self.require_factor_target_in_uow(run.run_id, run.binding, now=now)
        if current != run:
            raise PermissionError("owner_lockout_run_changed")
        old = await self._row("owner_lockout_runs", "id", str(run.run_id))
        if parse_run_columns(old, self._authenticator) != run:
            raise PermissionError("owner_lockout_run_changed")

        pin = await self._authority_row("authentication_grants", str(pin_grant_id))
        pin_challenge = await self._authority_row(
            "authentication_challenges", _canonical_uuid(pin["challenge_id"])
        )
        pin_credential = await self._authority_row(
            "auth_credentials", _canonical_uuid(pin_challenge["credential_id"])
        )
        presence = await self._authority_row("local_presence_receipts", str(presence_receipt_id))
        recovery = await self._authority_row("authentication_grants", str(recovery_grant_id))
        recovery_challenge = await self._authority_row(
            "authentication_challenges", _canonical_uuid(recovery["challenge_id"])
        )
        code = await self._authority_row(
            "auth_credentials", _canonical_uuid(recovery_challenge["credential_id"])
        )

        evidence = OwnerLockoutFactorEvidenceV1.model_validate(
            {
                "schema_version": "tuntun.owner-lockout.factors.v1",
                "run_id": str(run.run_id),
                "binding_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.binding.v1", canonical_bytes(run.binding)
                ),
                "pin_grant_id": str(pin_grant_id),
                "pin_credential_id": _canonical_uuid(pin_credential["id"]),
                "pin_credential_version": pin_credential["version"],
                "presence_receipt_id": str(presence_receipt_id),
                "recovery_code_credential_id": _canonical_uuid(code["id"]),
                "recovery_code_credential_version": code["version"],
                "recovery_challenge_id": _canonical_uuid(recovery_challenge["id"]),
                "recovery_grant_id": str(recovery_grant_id),
                "code_consumed_audit_event_id": str(code_consumed_audit_event_id),
                "grant_issued_audit_event_id": str(grant_issued_audit_event_id),
                "consumed_at": consumed_timestamp,
                "recovery_grant_expires_at": recovery["expires_at"],
            },
            strict=True,
        )
        updated = OwnerLockoutRun.model_validate(
            {
                **run.model_dump(mode="python"),
                "factors": evidence,
                "state": "factors_consumed",
                "revision": 3,
                "updated_at": timestamp,
            },
            strict=True,
        )
        values = run_columns(updated)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        # Authenticate the complete new phase, projection and binding links.
        parse_run_columns(values, self._authenticator)

        # This independently verifies the actual factors/audit rows, challenge,
        # exact six run-owned artifacts, frozen prior set and preserved state.
        # It does not retire anything or advance the recovery generation.
        await self.require_exact_prior_authority_in_uow(updated, now=now)

        # The source rows have now passed the strict durable factor verifier.
        # Do not record a factor completion already expired at this observation.
        if any(
            not timestamp < _text_value(row["expires_at"])
            for row in (pin, presence, recovery)
        ):
            raise PermissionError("owner_lockout_factor_deadline_elapsed")

        names = tuple(sorted(name for name in values if name != "id"))
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET "
                    + ",".join(f"{name}=?" for name in names)
                    + (
                        " WHERE id=? AND revision=? AND state=? "
                        "AND integrity_key_id=? AND integrity_hmac=?"
                    ),
                    tuple(values[name] for name in names)
                    + (
                        str(run.run_id),
                        run.revision,
                        run.state,
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")
        return updated
```

The extra raw old-row load is intentional and small: the complete public loader checks linked evidence, while the raw authenticated row supplies the exact MAC/key pair for CAS, matching existing `record_replacement_in_uow:1297`. No caller may pass a fake old integrity value. There is one actual SQL writer, so the row comparisons and subsequent CAS are not separated by another SQL transaction.

`OwnerLockoutFactorEvidenceV1.model_validate(..., strict=True)` rejects non-integer/bool/out-of-range credential versions and malformed stored expiry. `_canonical_uuid` rejects malformed SQL identifiers. The subsequent existing factor reader checks every actual scope and link, verifies recovery binding MAC material, presence payload/signature, exact consumed/issued timestamps, actual audit row canonical body and HMAC, and candidate-era issuance windows. Therefore constructing typed evidence here is not itself treated as proof.

The deadline guard after `require_exact_prior_authority_in_uow` uses already-verified original row values and the supplied observation time; it does not pretend that `now` advanced while awaiting. The service remains responsible for sampling a fresh time after this method returns and immediately before commit, then checking all original deadlines. No repository clock or service lifecycle is introduced.

## Evidence provenance and preserved checks

The method resolves the PIN credential through actual PIN grant → actual challenge → actual credential. It resolves the recovery code through the newly issued actual recovery grant → actual recovery challenge → actual code row. Supplied audit UUIDs are the drafts actually appended by `RecoveryService`, not the newest row found by correlation. `_factor_rows(updated)` finds exactly those two audit rows and the existing verifier recreates each expected canonical draft using its exact retained event ID. A different genuine event ID is insufficient unless the full event semantics and actual record link match.

`require_exact_prior_authority_in_uow` (`owner_lockout_repositories.py:1087`) begins with `require_factors_and_challenge_in_uow`; it then loads the frozen snapshot, derives exactly six run-owned locators, rejects collisions with the frozen set, compares the full current prior projection without those six against the exact frozen members, compares preserved owner state with only the actually consumed code normalized, and validates every run-owned row linkage. Keep this implementation unchanged. Calling it for the proposed in-memory `factors_consumed` run is valid: it loads the persisted snapshot, but does not require the persisted run to have already transitioned. The CAS follows it.

The helper split retains all actual challenge checks: purpose-separated `owner_recovery`, challenge hash, snapshot HMAC, complete prepare binding derived from the replacement binding, RP/origin/capability/reserved ID/owner generation/profile version/idempotency, no session/ordinary-preparation promotion, original deadlines, and credential/public-key collision checks. Strict run parsing separately authenticates the candidate's user handle, attestation commitment and immutable reservation links. This does not claim that the still-missing real reservation/attestation producer has been implemented.

The recorder is an internal trusted producer API, not remote authorization. SQL row IDs cannot independently prove that their creation occurred in the same native transaction; same-writer provenance comes from the single real `RecoveryService` call path and the bound UoW. The durable reader independently authenticates what happened. Do not expose `record_factors_in_uow` or an evidence DTO as a route, and do not replace its actual-row reader with acceptance of caller-provided fields.

## Focused verification boundary

No tests were executed here. ROOT can verify this half with the accepted `factor_inputs` fixture and actual temporary SQLCipher custody: complete real factors/audits in one original, record before commit, load afterward, and pass the existing replacement factor reader. Negative cases should target wrong complete binding/phase/epoch, exact row or event cross-link, changed frozen prior, same-timestamp mismatch, expiry at recorder observation, and run CAS failure with all factor/audit effects rolled back. Existing finish tests verify the extracted helper preserves their behavior. The service's advancing-time/final-expiry and terminal custody cases remain in its separate implementation slice.

Self-review: complete method bodies with current names/imports, no placeholder verifier or adapter cycle, no record/migration change, actual-row provenance, exact MAC CAS, frozen snapshot preserved, existing challenge/candidate consumers retained, no lifecycle replanning, and no runtime/project-completion claim.
