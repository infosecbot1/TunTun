# Candidate staging: narrow repository delta

2026-09-24. Markdown-only source proposal against the implemented reservation and
factor recorder. No Python edit/import/execution, tests, Git, installation, native,
network or cleanup operation was performed. `C/` means
`apps/core/src/tuntun_core/`.

The actual persisted model is `OwnerLockoutRun`, not `OwnerLockoutRunRecord`; use
the existing name and return the authenticated model loaded from SQL. No new alias,
schema, policy, public endpoint or candidate registry is needed.

## Contract

`stage_candidate_in_uow(observed_run, staged_run, *, now)` is a strict one-time
`reserved/revision=1 -> candidate_verified/revision=2` writer. The coordinator has
already verified the actual attestation outside SQL and reauthenticated the same
closed-enrollment scope and exact observed canonical challenge under this final
original writer. The repository independently authenticates the old and new run,
current scope/epoch, prepare/final binding linkage, canonical candidate collisions,
frozen prior authority and preserved state before the CAS.

The candidate and updated run use the final writer observation for `verified_at`
and `updated_at`; `expires_at` stays exactly the reservation expiry. The candidate
has no live credential authority. Only candidate JSON, binding JSON, phase/revision,
update time and the new full-row integrity seal are written. The challenge is not
consumed, and the snapshot, factors, credentials and epoch are not mutated.

This method does not handle replay by updating an existing candidate. The
coordinator's authenticated identical-request replay returns frozen evidence
without calling the staging method. A stale reserved observation fails closed.

## Port and imports

Add to `OwnerLockoutRepositoryPort` in
`C/services/auth/owner_lockout_ports.py`:

```python
    async def stage_candidate_in_uow(
        self,
        observed_run: OwnerLockoutRun,
        staged_run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...
```

No new imports are required in that file or in
`C/adapters/sqlcipher/owner_lockout_repositories.py` for the following code. Existing
imports already include `datetime`, `OwnerLockoutRun`, `RetirementSnapshot`,
`_member_from_row`, `_select_prior_in_tx`, `run_columns`, `parse_run_columns` and
`utc_storage`. The first two helper functions are in the same repository module,
not imports to add. Do not import candidate proof or the coordinator into records
or this repository.

## Complete repository source

Add these two methods to `SqlOwnerLockoutRepository`. The private helper is limited
to pre-factor phases. It reuses the established complete selectors, member
commitments and preserved-state normalization; it does not define new retirement
policy or relax a factor/finish guard.

```python
    async def _require_candidate_prior_authority_in_uow(
        self, run: OwnerLockoutRun
    ) -> RetirementSnapshot:
        if (
            type(run) is not OwnerLockoutRun
            or run.state not in {"reserved", "candidate_verified"}
            or run.factors is not None
            or run.replacement is not None
        ):
            raise PermissionError("owner_lockout_candidate_phase_required")
        snapshot = await self._snapshot(run)
        owned = ("webauthn_challenges", run.reservation.registration_challenge_id)
        frozen = {(member.kind, member.locator): member for member in snapshot.members}
        if owned in frozen:
            raise PermissionError("owner_lockout_run_artifact_collision")
        packed = await self._uow.run_sync(lambda tx: _select_prior_in_tx(tx, run.scope))
        live = {}
        for kind, items in packed:
            member = _member_from_row(kind, dict(items), self._authenticator)
            live[(member.kind, member.locator)] = member
        if owned not in live:
            raise PermissionError("owner_lockout_run_artifact_missing")
        if {key: member for key, member in live.items() if key != owned} != frozen:
            raise PermissionError("owner_lockout_prior_authority_changed")
        if await self._preserved(run.scope) != snapshot.preserved_owner_state_commitment:
            raise PermissionError("owner_lockout_preserved_authority_changed")
        return snapshot

    async def stage_candidate_in_uow(
        self,
        observed_run: OwnerLockoutRun,
        staged_run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if type(observed_run) is not OwnerLockoutRun or type(staged_run) is not OwnerLockoutRun:
            raise TypeError("owner_lockout_exact_candidate_transition_required")
        timestamp = utc_storage(now)
        old = await self._row("owner_lockout_runs", "id", str(observed_run.run_id))
        current = parse_run_columns(old, self._authenticator)
        if current != observed_run:
            raise PermissionError("owner_lockout_run_changed")
        if (
            current.state != "reserved"
            or current.revision != 1
            or current.updated_at != current.reservation.created_at
            or any(
                value is not None
                for value in (
                    current.candidate,
                    current.binding,
                    current.factors,
                    current.replacement,
                    current.closed_at,
                    current.close_reason,
                )
            )
        ):
            raise PermissionError("owner_lockout_reserved_run_required")
        if not current.updated_at <= timestamp < current.reservation.expires_at:
            raise PermissionError("owner_lockout_original_deadline_elapsed")

        # This reloads the actual complete reserved bundle, authenticates its
        # snapshot and canonical by-ID challenge, and requires the before-epoch.
        challenge = await self.require_reservation_bundle_in_uow(current, now=now)

        # Reparse canonical serialized fields rather than trusting an exact-class
        # model_construct/model_copy value or a caller's claim of validation.
        values = run_columns(staged_run)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        staged = parse_run_columns(values, self._authenticator)
        if staged != staged_run:
            raise PermissionError("owner_lockout_candidate_projection_mismatch")
        candidate = staged.candidate
        if (
            staged.reservation != current.reservation
            or staged.state != "candidate_verified"
            or staged.revision != 2
            or candidate is None
            or staged.binding is None
            or staged.factors is not None
            or staged.replacement is not None
            or staged.closed_at is not None
            or staged.close_reason is not None
            or staged.updated_at != timestamp
            or candidate.verified_at != timestamp
            or candidate.expires_at != current.reservation.expires_at
        ):
            raise PermissionError("owner_lockout_candidate_transition_invalid")

        # Existing candidate checker retains the exact prepare/final binding
        # equality and canonical UUID/hash/credential-bytes/COSE collision check.
        # It only reads; it neither requires persistence of staged nor consumes.
        candidate_challenge = await self._require_candidate_and_challenge_in_uow(
            staged, now=now
        )
        if candidate_challenge != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        snapshot = await self._require_candidate_prior_authority_in_uow(current)

        # Only these seven columns may differ. The HMAC covers all run columns,
        # including the unchanged reservation/scope/deadline/empty factor fields.
        names = (
            "candidate_json",
            "binding_json",
            "state",
            "revision",
            "updated_at",
            "integrity_key_id",
            "integrity_hmac",
        )
        for name in values:
            if name not in names and (
                type(values[name]) is not type(old[name]) or values[name] != old[name]
            ):
                raise PermissionError("owner_lockout_candidate_immutable_column_changed")
        changed = await self._uow.run_sync(
            lambda tx: (
                tx.exec_driver_sql(
                    "UPDATE owner_lockout_runs SET candidate_json=?,binding_json=?,state=?,"
                    "revision=?,updated_at=?,integrity_key_id=?,integrity_hmac=? "
                    "WHERE id=? AND state='reserved' AND revision=1 "
                    "AND integrity_key_id=? AND integrity_hmac=?",
                    tuple(values[name] for name in names)
                    + (
                        str(current.run_id),
                        old["integrity_key_id"],
                        old["integrity_hmac"],
                    ),
                ).rowcount
            )
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")

        # SQL readback, not a transition object returned through run_sync. Scalar
        # packed rows are copied across the worker; parsing occurs here.
        loaded = await self.load_in_uow(current.run_id)
        readback = await self._row("owner_lockout_runs", "id", str(current.run_id))
        if loaded != staged or readback != values:
            raise PermissionError("owner_lockout_candidate_readback_mismatch")
        canonical = await self.require_reservation_bundle_in_uow(loaded, now=now)
        if canonical != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        if await self._require_candidate_prior_authority_in_uow(loaded) != snapshot:
            raise PermissionError("owner_lockout_snapshot_link_mismatch")
        return loaded
```

The CAS guard uses the exact authenticated source seal, old phase and old revision.
The new seal authenticates the complete strict record and phase links. SQL writes
only the seven named columns, so neither reservation nor factor/replacement fields
can be changed accidentally by a future addition to `run_columns`.

The two prior-authority checks are before CAS and after actual readback. Only the
one existing, authenticated run challenge is excluded. There is no capacity
recalculation that counts it as new prior authority and no premature normalization
of future factor consumption. Ordinary allowed volatile changes retain the existing
`_member_from_row` / `_preserved` semantics; “unchanged” means the adopted protected
authority commitment, not arbitrary byte equality of mutable counters.

`_require_candidate_and_challenge_in_uow` checks **all canonical credential rows**,
including revoked/foreign rows, for UUID, credential hash, credential bytes and COSE
public-key equality. Keep that existing policy. Other staged candidates are not a
second credential registry; same-owner concurrent unfinished runs are already
excluded by reservation uniqueness, and final insertion retains its canonical
collision check. This delta does not invent a broader staged-key registry.

## Concrete coordinator hazards

1. **The method cannot prove which verifier produced `staged_run`.** It is an internal
   hook, not a DTO endpoint. The coordinator must call actual
   `WebAuthnCeremonyVerifier.verify_registration` after the preflight original has
   rolled back/exited and its terminal release is proven. Do not run that call in
   `run_sync`, accept a browser-created `VerifiedWebAuthnRegistration`, or treat a
   valid recovery-key request signature as valid attestation.
2. **Retain and compare the whole observed challenge.** The final writer must reload
   the exact observed reserved run and canonical challenge and compare both with
   its pre-cryptography observation. The method receives no `observed_challenge`
   argument; candidate challenge hash alone cannot prove unchanged options or other
   challenge fields across that window. The method independently authenticates the
   current challenge twice, but the coordinator owns cross-transaction equality.
3. **Use actual output fields, and stored scope fields where output has none.** Copy
   credential bytes/public COSE/sign count/AAGUID/format/device type/backup state/
   transports from the real verifier result. Require its actual `user_verified`.
   `VerifiedWebAuthnRegistration` has no user-handle field: use the authenticated
   reservation's user handle, which the existing options producer bound. RP/origin,
   challenge ID/hash and reserved credential UUID also come from authenticated
   records, never browser metadata.
4. **Keep proof/request meanings exact.** Use `candidate_attestation_bytes` from the
   proof proposal/module. The persisted request commitment is private HMAC over
   those canonical bytes under `auth.owner-lockout.attestation-request.v1`; the
   signed public SHA-256 additionally has its specified domain prefix. Do not put
   that public digest into the private commitment field. Build proof scope from
   authenticated reservation, and recheck the same proof/DTO in the final writer.
5. **Preserve all action IDs.** Derive the replacement binding from the authenticated
   prepare binding, changing only action name and parameter commitment. Validate
   the new `ActionBinding`; do not mint new proposal, turn, session or idempotency
   IDs. Existing `require_pending` performs the exact reverse comparison.
6. **No await may bypass the final freshness fence.** This method receives a sampled
   time and performs awaited checks after CAS. The coordinator must reread clock
   after the return, reject regression below every retained observation including
   `staged.updated_at`, recheck original reservation/candidate deadline and proof
   freshness, then commit. It cannot take a new 120-second deadline or refresh an
   already frozen candidate during replay.
7. **Retain original custody on every failure.** Both preflight and final writer are
   bound to the same acquired closed-enrollment lease and exact factory. Close the
   preflight original fully before allocating/binding the final original. The
   repository never allocates, commits, retries or re-signs stored history. Preserve
   actual cancellation/commit-error outcome and do not auto-run a second stage after
   a lost commit reply. Authenticate replay only after original terminal release.

No runtime result or coordinator completeness is claimed by this source proposal.
