# First actual DPoP: repository and ports delta

2026-09-24. Source-only implementation proposal for ROOT. No Python, import, test,
lint, Git, network, installed, native or cleanup operation was performed for this
note. ROOT owns applying and verifying all Python. The agreed three proof methods
and narrow historical receipt getter below are the entire new repository surface.
Existing schema/version is unchanged.

The existing qualification SQL projection has **13 sealed columns: 11 semantic
columns plus integrity_key_id/integrity_hmac**, not 14. Both migration 0026 and the
existing parser establish this. The authenticator, exact projection parser and
database immutability/uniqueness constraints remain in force.

## Dependencies and integration

- ROOT supplies `require_dpop_iat_freshness(iat: int, *, now: datetime)` in dpop.py,
  preserving the verifier's exact integer-second ±120-second rule. It is called
  below at original proof time and retained fresh caller time. Neither coordinator
  nor repository samples a private clock.
- Audit agent's `.superpowers/sdd/owner-lockout-dpop-audit-delta.md` supplies
  `_require_qualification_audit(run, qualification, login)`
  and the terminal `load_in_uow` integration. This must be applied together with
  this writer. The readback is not complete until the actual audit row is read,
  authenticated, and compared to the bounded expected draft.
- Coordinator appends the real audit before `record_qualification_in_uow`, and
  returns the already authenticated terminal receipt without appending another
  audit when the run is already qualified. It uses the same original throughout.
- Do not import `_webauthn_challenge_from_row` from owner_auth_repositories: that
  module already imports this repository. The local historical reconstruction
  below uses existing record and challenge-verifier dependencies, avoiding a cycle.
- Historical qualification reads require their authenticated receipt, immutable
  login evidence and durable audit. They do not require the qualifying session to
  remain live or its old replay row to remain retained. Actual current requests
  always pass the separate live SQL check below.

## owner_lockout_records.py

Add the following next to `login_evidence_columns`, then replace the inline
11-field dictionary in `parse_qualification_columns` with
`qualification_columns(qualification)`. Do not change any other parser predicate.

```python
def qualification_columns(qualification: OwnerLockoutQualificationV1) -> dict[str, object]:
    if type(qualification) is not OwnerLockoutQualificationV1:
        raise TypeError("owner_lockout_exact_qualification_required")
    return {
        "id": qualification.receipt_id,
        "run_id": qualification.run_id,
        "installation_epoch_id": qualification.installation_epoch_id,
        "household_id": qualification.household_id,
        "owner_subject_id": qualification.owner_subject_id,
        "recovery_generation": qualification.recovery_generation,
        "replacement_credential_id": qualification.replacement_credential_id,
        "login_challenge_id": qualification.login_challenge_id,
        "login_admin_session_id": qualification.login_admin_session_id,
        "qualified_at": qualification.qualified_at,
        "receipt_json": qualification.canonical(),
    }
```

## owner_lockout_ports.py

Import `LoopbackDpopVerification` from dpop and `OwnerLockoutQualificationV1` from
records. Add these methods to `OwnerLockoutRepositoryPort`:

```python
    async def find_session_run_in_uow(
        self, admin_session_id: UUID
    ) -> OwnerLockoutRun | None: ...

    async def require_verified_session_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        proof_public_key_p256_jwk_json: bytes,
        next_nonce_sha256: bytes,
        verified_at: datetime,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1 | None: ...

    async def record_qualification_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        proof_public_key_p256_jwk_json: bytes,
        next_nonce_sha256: bytes,
        verified_at: datetime,
        audit_event_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1: ...

    async def require_qualification_in_uow(
        self, run: OwnerLockoutRun
    ) -> OwnerLockoutQualificationV1: ...
```

## owner_lockout_repositories.py: imports and exact insertion

Extend the existing dpop import with `LoopbackDpopVerification` and
`require_dpop_iat_freshness`; extend the records import with
`qualification_columns`. Existing uuid4, canonicalization, hashing, replace,
parse_utc_storage, utc_storage, record, scope, PackedRow/PackedRows and partial
imports suffice for the implementation below.

Add exactly this entry to `_insert_evidence_in_tx`'s allowed dictionary:

```python
        "owner_lockout_qualifications": {
            "id",
            "run_id",
            "installation_epoch_id",
            "household_id",
            "owner_subject_id",
            "recovery_generation",
            "replacement_credential_id",
            "login_challenge_id",
            "login_admin_session_id",
            "qualified_at",
            "receipt_json",
            "integrity_key_id",
            "integrity_hmac",
        },
```

## Repository-local helpers

Place before `SqlOwnerLockoutRepository`. The first helper requires the actual
credential-backed session authority; zero *run* matches alone permits ordinary
behavior. Missing/duplicate actual authority is never an unrelated session result.

```python
def _session_authority_in_tx(
    tx: UnitOfWorkProtocol, admin_session_id: str
) -> PackedRow:
    rows = tx.exec_driver_sql(
        "SELECT * FROM webauthn_session_authorities WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    if len(rows) != 1:
        raise PermissionError("owner_lockout_dpop_session_link_missing")
    row = _scalar_row(rows[0])
    if (
        set(row) != {"admin_session_id", "credential_id", "credential_version", "created_at"}
        or row["admin_session_id"] != admin_session_id
        or type(row["credential_version"]) is not int
        or row["credential_version"] < 1
    ):
        raise PermissionError("owner_lockout_dpop_session_link_invalid")
    _canonical_uuid(row["credential_id"])
    created = _text_value(row["created_at"])
    if utc_storage(parse_utc_storage(created)) != created:
        raise PermissionError("owner_lockout_dpop_session_link_invalid")
    return _pack_row(row)


def _verified_session_rows_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    admin_session_id: str,
    credential_id: str,
    jti_sha256: bytes,
) -> PackedRows:
    authority = dict(_session_authority_in_tx(tx, admin_session_id))
    proofs = tx.exec_driver_sql(
        "SELECT * FROM loopback_session_proofs WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    replays = tx.exec_driver_sql(
        "SELECT * FROM loopback_dpop_replays WHERE jti_sha256=? LIMIT 2",
        (jti_sha256,),
    ).fetchall()
    if len(proofs) != 1 or len(replays) != 1:
        raise PermissionError("owner_lockout_actual_dpop_transition_required")
    rows = {
        "authority": authority,
        "session": _row_by_id_in_tx(tx, "admin_sessions", admin_session_id),
        "credential": _row_by_id_in_tx(tx, "webauthn_credentials", credential_id),
        "proof": _scalar_row(proofs[0]),
        "replay": _scalar_row(replays[0]),
    }
    return tuple((name, _pack_row(row)) for name, row in sorted(rows.items()))


def _historical_login_challenge(
    row: Mapping[str, object], run: OwnerLockoutRun
) -> WebAuthnChallengeRecord:
    # This creates the original unconsumed snapshot solely for authenticating it.
    # The caller compares every actual consumed SQL column afterward.
    return WebAuthnChallengeRecord(
        id=UUID(_canonical_uuid(row["id"])),
        purpose="login",
        challenge_bytes=_bytes_value(row["challenge_bytes"]),
        challenge_sha256=_bytes_value(row["challenge_sha256"]),
        public_key_options_json=_bytes_value(row["public_key_options_json"]),
        binding_json=None,
        binding_hmac_key_id=None,
        binding_hmac=None,
        snapshot_hmac_key_id=_text_value(row["snapshot_hmac_key_id"]),
        snapshot_hmac=_bytes_value(row["snapshot_hmac"]),
        household_id=UUID(run.scope.household_id),
        subject_id=None,
        credential_id=None,
        prepared_mutation_id=None,
        auth_grant_id=None,
        admin_session_id=None,
        idempotency_key=None,
        access_mode="loopback",
        rp_id=run.reservation.rp_id,
        origin=run.reservation.origin,
        capability="owner_admin",
        owner_generation=run.scope.owner_generation,
        profile_version=run.scope.profile_version,
        session_version=None,
        issued_at=parse_utc_storage(_text_value(row["issued_at"])),
        expires_at=parse_utc_storage(_text_value(row["expires_at"])),
        consumed_at=None,
    )


def _require_verified_session_rows(
    rows: Mapping[str, Mapping[str, object]],
    run: OwnerLockoutRun,
    *,
    principal: AdminSessionPrincipal,
    verification: LoopbackDpopVerification,
    proof_public_key_p256_jwk_json: bytes,
    next_nonce_sha256: bytes,
    verified_at: datetime,
    now: datetime,
) -> None:
    replacement, candidate = run.replacement, run.candidate
    if replacement is None or candidate is None:
        raise PermissionError("owner_lockout_replacement_not_committed")
    authenticated = utc_storage(principal.authenticated_at)
    observed = utc_storage(verified_at)
    timestamp = utc_storage(now)
    if (
        principal.household_id != UUID(run.scope.household_id)
        or principal.subject_id != UUID(run.scope.owner_subject_id)
        or principal.owner_generation != run.scope.owner_generation
        or principal.profile_version != run.scope.profile_version
        or principal.session_version != 1
        or principal.access_mode != "loopback"
        or not replacement.committed_at <= authenticated <= observed <= timestamp
        or run.updated_at > observed
        or not now < principal.idle_expires_at
        or not now < principal.absolute_expires_at
    ):
        raise PermissionError("owner_lockout_dpop_authority_mismatch")
    canonical = candidate.canonical_record(
        run.reservation, parse_utc_storage(replacement.committed_at)
    )
    credential = rows["credential"]
    count, last_used = credential["sign_count"], credential["last_used_at"]
    if (
        type(count) is not int
        or not canonical.sign_count <= count <= 4294967295
        or type(last_used) is not str
        or not authenticated <= last_used <= timestamp
        or utc_storage(parse_utc_storage(last_used)) != last_used
    ):
        raise PermissionError("owner_lockout_dpop_credential_lifecycle_invalid")
    expected_credential: dict[str, object] = {
        "id": str(canonical.id),
        "household_id": str(canonical.household_id),
        "subject_id": str(canonical.subject_id),
        "capability": canonical.capability,
        "credential_id_bytes": canonical.credential_id_bytes,
        "credential_id_sha256": canonical.credential_id_sha256,
        "public_key_cose": canonical.public_key_cose,
        "user_handle": canonical.user_handle,
        "sign_count": count,
        "transports_json": json.dumps(list(canonical.transports), separators=(",", ":")),
        "rp_id": canonical.rp_id,
        "origin": canonical.origin,
        "owner_generation": canonical.owner_generation,
        "profile_version": canonical.profile_version,
        "credential_version": 1,
        "aaguid": canonical.aaguid,
        "attestation_format": canonical.attestation_format,
        "device_type": canonical.device_type,
        "backed_up": 1 if canonical.backed_up else 0,
        "created_at": utc_storage(canonical.created_at),
        "last_used_at": last_used,
        "revoked_at": None,
    }
    if credential != expected_credential:
        raise PermissionError("owner_lockout_dpop_credential_mismatch")
    if rows["session"] != {
        "id": str(principal.admin_session_id),
        "household_id": str(principal.household_id),
        "subject_id": str(principal.subject_id),
        "auth_grant_id": None,
        "owner_generation": principal.owner_generation,
        "profile_version": principal.profile_version,
        "session_version": 1,
        "access_mode": "loopback",
        "authenticated_at": authenticated,
        "idle_expires_at": utc_storage(principal.idle_expires_at),
        "absolute_expires_at": utc_storage(principal.absolute_expires_at),
        "revoked_at": None,
    }:
        raise PermissionError("owner_lockout_dpop_session_mismatch")
    if rows["authority"] != {
        "admin_session_id": str(principal.admin_session_id),
        "credential_id": replacement.replacement_credential_id,
        "credential_version": 1,
        "created_at": authenticated,
    }:
        raise PermissionError("owner_lockout_dpop_session_authority_mismatch")
    if rows["proof"] != {
        "token_sha256": verification.token_sha256,
        "admin_session_id": str(principal.admin_session_id),
        "proof_public_key_p256_jwk_json": proof_public_key_p256_jwk_json,
        "current_nonce_sha256": next_nonce_sha256,
        "issued_at": authenticated,
        "nonce_issued_at": observed,
        "revoked_at": None,
    }:
        raise PermissionError("owner_lockout_dpop_post_nonce_mismatch")
    if rows["replay"] != {
        "jti_sha256": verification.jti_sha256,
        "token_sha256": verification.token_sha256,
        "seen_at": observed,
        "expires_at": utc_storage(principal.absolute_expires_at),
    }:
        raise PermissionError("owner_lockout_dpop_replay_transition_mismatch")
```

## SqlOwnerLockoutRepository methods

Add the methods below. In qualified state, an older pending-session evidence
row stays usable; a new ordinary login deliberately creates no further evidence.
Such an absent row is allowed only with an actual session authenticated no earlier
than the authenticated qualification timestamp. This does not mint evidence or
change the first winning receipt.

```python
    async def find_session_run_in_uow(
        self, admin_session_id: UUID
    ) -> OwnerLockoutRun | None:
        if type(admin_session_id) is not UUID or admin_session_id.int == 0:
            raise TypeError("owner_lockout_exact_session_id_required")
        authority = dict(
            await self._uow.run_sync(
                lambda tx: _session_authority_in_tx(tx, str(admin_session_id))
            )
        )
        credential_id = UUID(_canonical_uuid(authority["credential_id"]))
        run = await self.find_replacement_credential_in_uow(credential_id)
        login_row = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", str(admin_session_id),
            required=False,
        )
        if run is None:
            if login_row is not None:
                raise PermissionError("owner_lockout_dpop_orphan_login_evidence")
            return None
        if run.state not in {"replacement_committed", "replacement_login_verified"}:
            raise PermissionError("owner_lockout_replacement_not_committed")
        if login_row is None:
            if run.state != "replacement_login_verified":
                raise PermissionError("owner_lockout_dpop_login_evidence_missing")
        else:
            login = parse_login_evidence_columns(login_row, run, self._authenticator)
            if (
                login.admin_session_id != str(admin_session_id)
                or login.replacement_credential_id != str(credential_id)
            ):
                raise PermissionError("owner_lockout_dpop_login_evidence_mismatch")
        return run

    async def require_verified_session_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        proof_public_key_p256_jwk_json: bytes,
        next_nonce_sha256: bytes,
        verified_at: datetime,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1 | None:
        if (
            type(run) is not OwnerLockoutRun
            or type(principal) is not AdminSessionPrincipal
            or type(verification) is not LoopbackDpopVerification
            or type(proof_public_key_p256_jwk_json) is not bytes
            or any(
                type(value) is not bytes or len(value) != 32
                for value in (
                    verification.token_sha256, verification.jti_sha256, next_nonce_sha256,
                )
            )
        ):
            raise TypeError("owner_lockout_exact_dpop_inputs_required")
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (
                principal.admin_session_id, principal.household_id, principal.subject_id,
            )
        ):
            raise TypeError("owner_lockout_exact_dpop_identifiers_required")
        if (
            AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True)
            != principal
        ):
            raise PermissionError("owner_lockout_dpop_principal_invalid")
        require_dpop_iat_freshness(verification.iat, now=verified_at)
        require_dpop_iat_freshness(verification.iat, now=now)
        try:
            canonical_key = canonicalize_p256_jwk_json(proof_public_key_p256_jwk_json)
        except (TypeError, ValueError) as error:
            raise PermissionError("owner_lockout_dpop_proof_key_invalid") from error
        if canonical_key != proof_public_key_p256_jwk_json:
            raise PermissionError("owner_lockout_dpop_proof_key_not_canonical")
        if await self.find_session_run_in_uow(principal.admin_session_id) != run:
            raise PermissionError("owner_lockout_dpop_run_changed")
        await self.require_committed_effects_in_uow(run)
        replacement = run.replacement
        if replacement is None:
            raise PermissionError("owner_lockout_replacement_not_committed")
        login_row = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", str(principal.admin_session_id),
            required=False,
        )
        login = (
            None if login_row is None
            else parse_login_evidence_columns(login_row, run, self._authenticator)
        )
        challenge_row: dict[str, object] | None = None
        if login is None:
            if (
                run.state != "replacement_login_verified"
                or utc_storage(principal.authenticated_at) < run.updated_at
            ):
                raise PermissionError("owner_lockout_dpop_login_evidence_missing")
        else:
            if (
                login.admin_session_id != str(principal.admin_session_id)
                or login.authenticated_at != utc_storage(principal.authenticated_at)
                or login.session_proof_key_sha256 != hashlib.sha256(canonical_key).hexdigest()
            ):
                raise PermissionError("owner_lockout_dpop_login_evidence_mismatch")
            challenge_row = await self._authority_row(
                "webauthn_challenges", login.login_challenge_id
            )
            challenge = _historical_login_challenge(challenge_row, run)
            self._challenges.require_login(
                challenge, run, authenticated_at=principal.authenticated_at
            )
            if challenge_row != _login_challenge_columns(challenge, login.authenticated_at):
                raise PermissionError("owner_lockout_dpop_consumed_challenge_mismatch")
        read_rows = partial(
            _verified_session_rows_in_tx,
            admin_session_id=str(principal.admin_session_id),
            credential_id=replacement.replacement_credential_id,
            jti_sha256=verification.jti_sha256,
        )
        before = await self._uow.run_sync(read_rows)
        _require_verified_session_rows(
            {name: dict(items) for name, items in before}, run,
            principal=principal,
            verification=verification,
            proof_public_key_p256_jwk_json=canonical_key,
            next_nonce_sha256=next_nonce_sha256,
            verified_at=verified_at,
            now=now,
        )
        # Reauthenticate the entire history/current epoch after awaited SQL work;
        # retain and compare actual request rows as well as evidence/challenge rows.
        await self.require_committed_effects_in_uow(run)
        if await self._uow.run_sync(read_rows) != before:
            raise PermissionError("owner_lockout_dpop_authority_changed")
        if await self._row(
            "owner_lockout_login_evidence", "admin_session_id", str(principal.admin_session_id),
            required=False,
        ) != login_row:
            raise PermissionError("owner_lockout_dpop_login_evidence_changed")
        if login is not None and await self._authority_row(
            "webauthn_challenges", login.login_challenge_id
        ) != challenge_row:
            raise PermissionError("owner_lockout_dpop_login_challenge_changed")
        return login

    async def record_qualification_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        principal: AdminSessionPrincipal,
        verification: LoopbackDpopVerification,
        proof_public_key_p256_jwk_json: bytes,
        next_nonce_sha256: bytes,
        verified_at: datetime,
        audit_event_id: UUID,
        now: datetime,
    ) -> OwnerLockoutQualificationV1:
        if type(audit_event_id) is not UUID or audit_event_id.int == 0:
            raise TypeError("owner_lockout_exact_qualification_audit_id_required")
        login = await self.require_verified_session_in_uow(
            run,
            principal=principal,
            verification=verification,
            proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
            next_nonce_sha256=next_nonce_sha256,
            verified_at=verified_at,
            now=now,
        )
        replacement, factors = run.replacement, run.factors
        if (
            run.state != "replacement_committed" or run.revision != 4
            or login is None or replacement is None or factors is None
        ):
            raise PermissionError("owner_lockout_pending_qualification_required")
        old = await self._row("owner_lockout_runs", "id", str(run.run_id))
        if parse_run_columns(old, self._authenticator) != run:
            raise PermissionError("owner_lockout_run_changed")
        login_row = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", login.admin_session_id
        )
        if parse_login_evidence_columns(login_row, run, self._authenticator) != login:
            raise PermissionError("owner_lockout_dpop_login_evidence_changed")
        observed = utc_storage(verified_at)
        qualification = OwnerLockoutQualificationV1.model_validate(
            {
                **run.scope.model_dump(mode="python"),
                "schema_version": "tuntun.owner-lockout.qualification.v1",
                "receipt_id": str(uuid4()),
                "run_id": str(run.run_id),
                "recovery_generation": replacement.recovery_generation_after,
                "replacement_credential_id": replacement.replacement_credential_id,
                "replacement_credential_id_sha256": replacement.replacement_credential_id_sha256,
                "replacement_public_key_sha256": replacement.replacement_public_key_sha256,
                "replacement_credential_version": replacement.replacement_credential_version,
                "rp_id": run.reservation.rp_id,
                "origin": run.reservation.origin,
                "recovery_proof_key_sha256": run.reservation.browser_proof_key_sha256,
                "login_proof_key_sha256": login.session_proof_key_sha256,
                "login_proof_jti_sha256": verification.jti_sha256.hex(),
                "login_proof_verified_at": observed,
                "binding_commitment": replacement.binding_commitment,
                "factor_evidence_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.factors.v1", factors.canonical()
                ),
                "replacement_evidence_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.replacement.v1", replacement.canonical()
                ),
                "retirement_receipt_id": replacement.retirement_receipt_id,
                "retirement_receipt_commitment": replacement.retirement_receipt_commitment,
                "login_challenge_id": login.login_challenge_id,
                "login_admin_session_id": login.admin_session_id,
                "login_audit_event_id": str(audit_event_id),
                "qualified_at": observed,
            },
            strict=True,
        )
        updated = OwnerLockoutRun.model_validate(
            {
                **run.model_dump(mode="python"),
                "state": "replacement_login_verified",
                "revision": 5,
                "updated_at": observed,
            },
            strict=True,
        )
        receipt_values = qualification_columns(qualification)
        receipt_values["integrity_key_id"], receipt_values["integrity_hmac"] = (
            self._authenticator.seal("auth.owner-lockout.qualification.v1", receipt_values)
        )
        if parse_qualification_columns(
            receipt_values, login_row, updated, self._authenticator
        ) != qualification:
            raise PermissionError("owner_lockout_qualification_link_mismatch")
        # This is the audit agent's real-row/authenticated reader, not an ID check.
        await self._require_qualification_audit(updated, qualification, login)
        values = run_columns(updated)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        if parse_run_columns(values, self._authenticator) != updated:
            raise PermissionError("owner_lockout_qualification_run_mismatch")
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_qualifications", receipt_values)
        )
        names = tuple(sorted(name for name in values if name != "id"))
        changed = await self._uow.run_sync(
            lambda tx: tx.exec_driver_sql(
                "UPDATE owner_lockout_runs SET "
                + ",".join(f"{name}=?" for name in names)
                + " WHERE id=? AND revision=? AND state=? "
                + "AND integrity_key_id=? AND integrity_hmac=?",
                tuple(values[name] for name in names)
                + (
                    str(run.run_id), 4, "replacement_committed",
                    old["integrity_key_id"], old["integrity_hmac"],
                ),
            ).rowcount
        )
        if changed != 1:
            raise PermissionError("owner_lockout_run_concurrent_transition")
        if await self.load_in_uow(run.run_id) != updated:
            raise PermissionError("owner_lockout_qualification_run_readback_mismatch")
        stored = await self._row("owner_lockout_qualifications", "run_id", str(run.run_id))
        stored_login = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", login.admin_session_id
        )
        loaded = parse_qualification_columns(stored, stored_login, updated, self._authenticator)
        if loaded != qualification or stored != receipt_values or stored_login != login_row:
            raise PermissionError("owner_lockout_qualification_readback_mismatch")
        if await self.require_verified_session_in_uow(
            updated,
            principal=principal,
            verification=verification,
            proof_public_key_p256_jwk_json=proof_public_key_p256_jwk_json,
            next_nonce_sha256=next_nonce_sha256,
            verified_at=verified_at,
            now=now,
        ) != login:
            raise PermissionError("owner_lockout_qualification_authority_changed")
        return loaded

    async def require_qualification_in_uow(
        self, run: OwnerLockoutRun
    ) -> OwnerLockoutQualificationV1:
        if type(run) is not OwnerLockoutRun:
            raise TypeError("owner_lockout_exact_run_required")
        if run.state != "replacement_login_verified" or run.revision != 5:
            raise PermissionError("owner_lockout_qualification_required")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        row = await self._row("owner_lockout_qualifications", "run_id", str(run.run_id))
        self._authenticator.require("auth.owner-lockout.qualification.v1", row)
        preliminary = parse_record(OwnerLockoutQualificationV1, row["receipt_json"], 32768)
        login_row = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", preliminary.login_admin_session_id
        )
        qualification = parse_qualification_columns(row, login_row, run, self._authenticator)
        login = parse_login_evidence_columns(login_row, run, self._authenticator)
        await self._require_qualification_audit(run, qualification, login)
        return qualification
```

## Required caller boundary

`verified_at` is the time at which the real verifier succeeded and nonce/replay
transition was recorded; it never changes. `now` is ROOT's latest retained clock
observation after awaited work. After this repository returns, the transaction owner
must observe and retain another fresh clock sample, reject any regression across
all prior samples, and recheck actual ordinary principal/session/credential and
DPoP iat freshness before its commit. It retains the same closed lease/original
through positive terminal close. Failure or cancellation rolls the proof rotation,
replay row, appended audit, receipt and CAS back together. No helper here commits,
opens another original, creates a token/session/credential, or treats a receipt as
authority to skip the current proof.

The no-coordinator guard in ROOT's ordinary writer must query the actual session's
credential reverse mapping without filtering by run state/key/expiry; a match
denies rather than omitting the qualifier. SQL/schema failures propagate.

Source review only: ROOT must evaluate and verify this proposal together with the
genuine proof writer and the audit agent's reader; this note makes no passing claim.
