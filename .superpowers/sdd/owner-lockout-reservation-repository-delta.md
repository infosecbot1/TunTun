# Internal reservation repository delta

2026-09-24. Source-only proposal against the current actual factor recorder.
This document contains proposed Python source, not an applied Python change. No
Python import, execution, test, Git, installation, native, network or cleanup
operation was performed. `C/` means `apps/core/src/tuntun_core/`.

## Scope and contract

This is the repository/port half of the already adopted internal reservation
producer. It inserts only a canonical WebAuthn challenge, authenticated reserved
run, and authenticated retirement snapshot. No migration, candidate transition,
credential, grant, session, audit, qualification, epoch advancement or public route
is added. The outer service owns one writer and terminal custody.

The service must acquire the existing closed-enrollment lease, bind its exact
factory original before entry, then call `lease.require_scope_in_uow(original,
expected_scope)`. The repository's scope check below verifies the current SQL
owner projection and narrow epoch; it does **not** replace that authenticated
installation/database/closure check. Repositories cannot authenticate the external
closed-enrollment files by receiving an `OwnerLockoutScope` value alone.

The service order is:

1. Under the bound writer, authenticate the lease scope.
2. Lookup `(installation_epoch_id, idempotency_key)` without a proof-key predicate.
   Compare the returned reservation's entire scope, canonical public JWK and hash,
   configured RP and origin with this request before exposing anything.
3. For a matching live run, call `require_reservation_bundle_in_uow` and return the
   stored state. Only `reserved` needs registration options returned to its caller;
   candidate/factor state must not restart registration.
4. For replacement/closed state, return the actual authenticated historical run
   with no options; never create a replacement request behind the same UUID.
5. For a genuinely new request, call `require_reservation_scope_in_uow`, mint IDs,
   take `snapshot_prior_owner_authority_in_uow` **before any run-owned challenge
   exists**, then construct real options and the sealed canonical challenge.
6. Call `insert_reserved_in_uow`. It independently repeats request, scope/epoch,
   snapshot, canonical challenge and capacity checks, inserts in FK order, and
   authenticates readback. The service freshly checks time after all awaited
   repository work and commits once, with no intervening await after its final
   pure guard except the commit itself.

No pending guard is weakened. In particular, `require_pending_finish_time` and
the actual factor recorder are unchanged. A strict real-options check is new on
the **reserved** path. Existing lower-level candidate fixtures deliberately have
minimal options JSON; their pending-challenge contract remains the existing full
snapshot/binding HMAC, candidate hash/time and exact final-binding checks.

## 1. Port additions

Add these methods to `C/services/auth/owner_lockout_ports.py`, inside
`OwnerLockoutRepositoryPort`; its existing imports cover every type here.

```python
    async def require_reservation_scope_in_uow(self, scope: OwnerLockoutScope) -> int: ...

    async def find_reservation_request_in_uow(
        self,
        *,
        installation_epoch_id: UUID,
        idempotency_key: UUID,
    ) -> OwnerLockoutRun | None: ...

    async def require_reservation_bundle_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> WebAuthnChallengeRecord: ...

    async def insert_reserved_in_uow(
        self,
        run: OwnerLockoutRun,
        snapshot: RetirementSnapshot,
        challenge: WebAuthnChallengeRecord,
        *,
        now: datetime,
    ) -> OwnerLockoutRun: ...
```

Add this method to `WebAuthnChallengeRepositoryPort` in
`C/services/auth/persistence.py`:

```python
    async def find_open_by_id_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_id: UUID,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord: ...
```

## 2. Canonical challenge lookup by ID

Add this complete method to `SqlWebAuthnChallengeRepository` in
`C/adapters/sqlcipher/owner_auth_repositories.py`. All referenced helpers already
exist in that file. Its result is the same canonical record/parser as the hash
lookup, not a second challenge authority. The primary key supplies uniqueness;
the purpose and live interval are checked in SQL and the record is parsed strictly.

```python
    async def find_open_by_id_in_uow(
        self,
        purpose: WebAuthnChallengePurpose,
        challenge_id: UUID,
        *,
        now: datetime,
    ) -> WebAuthnChallengeRecord:
        purpose = cast(
            WebAuthnChallengePurpose,
            _literal(purpose, _WEBAUTHN_PURPOSES, "webauthn purpose is invalid"),
        )
        if type(challenge_id) is not UUID or challenge_id.int == 0:
            raise TypeError("webauthn challenge ID must be an exact nonzero UUID")
        now = _require_datetime(now, "webauthn challenge observation")
        now_text = utc_storage(now)
        row = await self._uow.run_sync(
            lambda tx: _row_dict(
                tx.exec_driver_sql(
                    "SELECT * FROM webauthn_challenges "
                    "WHERE purpose=? AND id=? AND consumed_at IS NULL "
                    "AND issued_at<=? AND expires_at>?",
                    (purpose, str(challenge_id), now_text, now_text),
                ).fetchone()
            )
        )
        if row is None:
            raise PermissionError("webauthn_challenge_not_open")
        return _webauthn_challenge_from_row(row)
```

## 3. Reserved challenge validation without changing pending semantics

In `C/services/auth/owner_lockout_challenge.py`, add `import base64`. Keep
`__init__` and `require_binding` unchanged. Replace `require_pending` with the
following three methods (including the retained public `require_pending`).

`_require_prepare` is precisely the former shared canonical challenge checks,
minus only candidate-dependent checks that remain below in `require_pending`.
`require_reserved` adds independent prepare-binding and options validation, because
the reserved phase intentionally has no final `run.binding` or candidate yet.

```python
    def _require_prepare(
        self,
        challenge: WebAuthnChallengeRecord,
        run: OwnerLockoutRun,
        *,
        now: datetime,
    ) -> ActionBinding:
        if type(challenge) is not WebAuthnChallengeRecord:
            raise PermissionError("owner_lockout_exact_challenge_required")
        reservation = run.reservation
        if challenge.snapshot_hmac_key_id != self._key_id or not hmac.compare_digest(
            _challenge_snapshot_hmac(self._root, challenge), challenge.snapshot_hmac
        ):
            raise PermissionError("owner_lockout_challenge_snapshot_invalid")
        if (
            challenge.purpose != "owner_recovery"
            or challenge.id != UUID(reservation.registration_challenge_id)
            or challenge.credential_id != UUID(reservation.reserved_credential_id)
            or challenge.household_id != UUID(reservation.household_id)
            or challenge.subject_id != UUID(reservation.owner_subject_id)
            or challenge.idempotency_key != UUID(reservation.idempotency_key)
            or challenge.rp_id != reservation.rp_id
            or challenge.origin != reservation.origin
            or challenge.capability != "owner_admin"
            or challenge.access_mode != "loopback"
            or challenge.owner_generation != reservation.owner_generation
            or challenge.profile_version != reservation.profile_version
            or any(
                value is not None
                for value in (
                    challenge.prepared_mutation_id,
                    challenge.auth_grant_id,
                    challenge.admin_session_id,
                    challenge.session_version,
                    challenge.consumed_at,
                )
            )
            or hashlib.sha256(challenge.challenge_bytes).digest() != challenge.challenge_sha256
            or utc_storage(challenge.issued_at) != reservation.created_at
            or utc_storage(challenge.expires_at) != reservation.expires_at
            or not challenge.issued_at <= now < challenge.expires_at
        ):
            raise PermissionError("owner_lockout_challenge_link_mismatch")
        return self.require_binding(
            challenge.binding_json,
            challenge.binding_hmac_key_id,
            challenge.binding_hmac,
        )

    def require_reserved(
        self,
        challenge: WebAuthnChallengeRecord,
        run: OwnerLockoutRun,
        authenticator: OwnerLockoutRecordAuthenticator,
        *,
        now: datetime,
    ) -> ActionBinding:
        if (
            type(run) is not OwnerLockoutRun
            or run.state != "reserved"
            or run.revision != 1
            or any(
                value is not None
                for value in (
                    run.candidate,
                    run.binding,
                    run.factors,
                    run.replacement,
                    run.closed_at,
                    run.close_reason,
                )
            )
            or run.updated_at != run.reservation.created_at
        ):
            raise PermissionError("owner_lockout_reserved_run_required")
        prepare = self._require_prepare(challenge, run, now=now)
        reservation = run.reservation
        if (
            prepare.action_name != "credential.owner_lockout.prepare"
            or prepare.resource_type != "credential"
            or prepare.resource_id != UUID(reservation.reserved_credential_id)
            or prepare.household_id != UUID(reservation.household_id)
            or prepare.subject_id != UUID(reservation.owner_subject_id)
            or prepare.idempotency_key != UUID(reservation.idempotency_key)
            or prepare.policy_version != "phase1-v1"
            or any(
                identifier.int == 0
                for identifier in (prepare.proposal_id, prepare.turn_id, prepare.session_id)
            )
            or prepare.parameter_commitment
            != authenticator.parameter_commitment(reservation.canonical())
        ):
            raise PermissionError("owner_lockout_prepare_binding_mismatch")
        expected_handle = hashlib.sha256(
            (
                f"{reservation.household_id}:{reservation.owner_subject_id}:"
                f"{reservation.owner_generation}:{reservation.profile_version}"
            ).encode("ascii")
        ).digest()
        if base64.b64decode(reservation.user_handle_b64, validate=True) != expected_handle:
            raise PermissionError("owner_lockout_user_handle_mismatch")
        if {
            "http://localhost:8787": "localhost",
            "http://127.0.0.1:8787": "127.0.0.1",
        }.get(reservation.origin) != reservation.rp_id:
            raise PermissionError("owner_lockout_loopback_relying_party_required")
        raw = challenge.public_key_options_json
        if type(raw) is not bytes or not 2 <= len(raw) <= 16384:
            raise PermissionError("owner_lockout_registration_options_invalid")
        options = parse_bounded_json_value(
            raw, max_bytes=16384, max_depth=6, max_containers=64, max_structure_tokens=512
        )
        if type(options) is not dict:
            raise PermissionError("owner_lockout_registration_options_invalid")
        rp, user, selection, algorithms = (
            options.get("rp"),
            options.get("user"),
            options.get("authenticatorSelection"),
            options.get("pubKeyCredParams"),
        )
        if (
            type(challenge.challenge_bytes) is not bytes
            or len(challenge.challenge_bytes) != 32
            or options.get("challenge")
            != base64.urlsafe_b64encode(challenge.challenge_bytes).rstrip(b"=").decode("ascii")
            or type(rp) is not dict
            or rp.get("id") != reservation.rp_id
            or type(user) is not dict
            or user.get("id")
            != base64.urlsafe_b64encode(expected_handle).rstrip(b"=").decode("ascii")
            or user.get("name") != reservation.owner_subject_id
            or type(selection) is not dict
            or selection.get("userVerification") != "required"
            or selection.get("residentKey") != "preferred"
            or selection.get("requireResidentKey") is not False
            or options.get("attestation") != "none"
            or type(options.get("timeout")) is not int
            or options.get("timeout") != 120000
            or type(algorithms) is not list
            or len(algorithms) != 1
            or type(algorithms[0]) is not dict
            or algorithms != [{"type": "public-key", "alg": -7}]
            or type(algorithms[0]["alg"]) is not int
            or options.get("excludeCredentials", []) != []
        ):
            raise PermissionError("owner_lockout_registration_options_invalid")
        return prepare

    def require_pending(
        self,
        challenge: WebAuthnChallengeRecord,
        run: OwnerLockoutRun,
        authenticator: OwnerLockoutRecordAuthenticator,
        *,
        now: datetime,
    ) -> None:
        reservation, candidate = run.reservation, run.candidate
        if (
            type(challenge) is not WebAuthnChallengeRecord
            or candidate is None
            or run.binding is None
        ):
            raise PermissionError("owner_lockout_exact_challenge_required")
        prepare = self._require_prepare(challenge, run, now=now)
        if (
            challenge.challenge_sha256.hex() != candidate.registration_challenge_sha256
            or not parse_utc_storage(candidate.verified_at)
            <= now
            < parse_utc_storage(candidate.expires_at)
        ):
            raise PermissionError("owner_lockout_challenge_link_mismatch")
        expected = run.binding.model_copy(
            update={
                "action_name": "credential.owner_lockout.prepare",
                "parameter_commitment": authenticator.parameter_commitment(reservation.canonical()),
            }
        )
        if prepare != expected:
            raise PermissionError("owner_lockout_prepare_binding_mismatch")
```

The options check validates the security-relevant output of the actual existing
`WebAuthnCeremonyVerifier.registration_options`; it does not invent an options
serializer, reserialize bytes, or re-sign a replay. Harmless RP/display names stay
producer-controlled and covered by the challenge snapshot HMAC. The narrow producer
uses empty excludes; candidate and finish collision checks remain mandatory later.
The fixed UV/ES256/loopback settings mirror the existing producer. No candidate is
accepted through this validator.

## 4. Share the quota check, but do not clean up during reservation

In `C/services/auth/owner_passkeys.py`, replace `_reserve_webauthn_challenge_slot`
with the following two complete functions. The existing ordinary entry point has
the same cleanup SQL and same subsequent check. The new helper is read-only and
uses the single existing `_MAX_OPEN_WEBAUTHN_CHALLENGES = 16` policy constant.

```python
def _require_webauthn_challenge_slot(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    now: datetime,
) -> None:
    now_text = utc_storage(now)
    rows = (
        tx.exec_driver_sql(
            "SELECT expires_at FROM webauthn_challenges "
            "WHERE household_id=? AND consumed_at IS NULL AND expires_at>? "
            "ORDER BY expires_at LIMIT ?",
            (str(household_id), now_text, _MAX_OPEN_WEBAUTHN_CHALLENGES + 1),
        )
        .mappings()
        .all()
    )
    try:
        expiries = tuple(parse_utc_storage(str(row["expires_at"])) for row in rows)
    except (TypeError, ValueError) as error:
        raise PermissionError("webauthn_challenge_quota_state_invalid") from error
    if any(expires_at <= now for expires_at in expiries):
        raise PermissionError("webauthn_challenge_quota_state_invalid")
    if len(expiries) >= _MAX_OPEN_WEBAUTHN_CHALLENGES:
        raise PermissionError("webauthn_challenge_quota_exceeded")


def _reserve_webauthn_challenge_slot(
    tx: UnitOfWorkProtocol,
    *,
    household_id: UUID,
    now: datetime,
) -> None:
    now_text = utc_storage(now)
    tx.exec_driver_sql(
        "DELETE FROM webauthn_challenges WHERE id IN "
        "(SELECT challenge.id FROM webauthn_challenges AS challenge "
        "WHERE challenge.expires_at<=? "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_runs AS run "
        "WHERE run.registration_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_login_evidence AS evidence "
        "WHERE evidence.login_challenge_id=challenge.id) "
        "AND NOT EXISTS (SELECT 1 FROM owner_lockout_qualifications AS qualification "
        "WHERE qualification.login_challenge_id=challenge.id) "
        "ORDER BY challenge.expires_at LIMIT ?)",
        (now_text, _CHALLENGE_CLEANUP_BATCH),
    )
    _require_webauthn_challenge_slot(tx, household_id=household_id, now=now)
```

The insertion method below calls only `_require_webauthn_challenge_slot`. Expired
but unconsumed prior challenges still belong to the retirement snapshot under the
existing complete selector. Even deleting those rows before the repeat check would
alter frozen membership; no deletion is necessary to admit a reservation because
only unconsumed, not-yet-expired challenges count toward the live slot limit.

## 5. Exact evidence inserts and request query

In `C/adapters/sqlcipher/owner_lockout_repositories.py`, add this import:

```python
from tuntun_core.services.auth.owner_passkeys import _require_webauthn_challenge_slot
```

Replace `_insert_evidence_in_tx` with this complete definition. Only two named
tables are added to its existing retirement-receipt allowlist. There is no upsert,
arbitrary table/column writer or generic lifecycle transition.

```python
def _insert_evidence_in_tx(
    tx: UnitOfWorkProtocol, table: str, values: Mapping[str, object]
) -> None:
    allowed = {
        "owner_lockout_runs": {
            "id",
            "idempotency_key",
            "installation_epoch_id",
            "household_id",
            "owner_subject_id",
            "owner_generation",
            "profile_version",
            "subject_authority_generation",
            "recovery_generation_before",
            "recovery_generation_after",
            "browser_proof_key_sha256",
            "reserved_credential_id",
            "registration_challenge_id",
            "reservation_json",
            "candidate_json",
            "binding_json",
            "recovery_grant_id",
            "factor_evidence_json",
            "replacement_evidence_json",
            "state",
            "revision",
            "created_at",
            "expires_at",
            "updated_at",
            "closed_at",
            "close_reason",
            "integrity_key_id",
            "integrity_hmac",
        },
        "owner_lockout_retirement_snapshots": {
            "run_id",
            "members_json",
            "member_count",
            "integrity_key_id",
            "integrity_hmac",
        },
        "owner_lockout_retirement_receipts": {
            "id",
            "run_id",
            "retired_at",
            "receipt_json",
            "integrity_key_id",
            "integrity_hmac",
        },
    }
    if table not in allowed or set(values) != allowed[table]:
        raise TypeError("owner_lockout_evidence_write_invalid")
    columns = tuple(sorted(values))
    changed = tx.exec_driver_sql(
        f"INSERT INTO {table} ({','.join(columns)}) VALUES ({','.join('?' for _ in columns)})",
        tuple(values[column] for column in columns),
    ).rowcount
    if changed != 1:
        raise RuntimeError("owner_lockout_evidence_write_lost")
```

Add these two narrow module-level helpers:

```python
def _reservation_requests_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    installation_epoch_id: str,
    idempotency_key: str,
) -> tuple[PackedRow, ...]:
    return tuple(
        _pack_row(_scalar_row(row))
        for row in tx.exec_driver_sql(
            "SELECT * FROM owner_lockout_runs "
            "WHERE installation_epoch_id=? AND idempotency_key=? LIMIT 2",
            (installation_epoch_id, idempotency_key),
        ).fetchall()
    )


def _require_reservation_ids_available_in_tx(
    tx: UnitOfWorkProtocol, run: OwnerLockoutRun
) -> None:
    reservation = run.reservation
    if tx.exec_driver_sql(
        "SELECT 1 FROM owner_lockout_runs WHERE id=? OR reserved_credential_id=? "
        "OR registration_challenge_id=? OR (installation_epoch_id=? AND household_id=? "
        "AND owner_subject_id=? AND state IN "
        "('reserved','candidate_verified','factors_consumed','replacement_committed')) LIMIT 1",
        (
            reservation.run_id,
            reservation.reserved_credential_id,
            reservation.registration_challenge_id,
            reservation.installation_epoch_id,
            reservation.household_id,
            reservation.owner_subject_id,
        ),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_reservation_conflict")
    if tx.exec_driver_sql(
        "SELECT 1 FROM webauthn_challenges WHERE id=? OR credential_id=? LIMIT 1",
        (reservation.registration_challenge_id, reservation.reserved_credential_id),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_registration_reservation_conflict")
    if tx.exec_driver_sql(
        "SELECT 1 FROM webauthn_credentials WHERE id=? LIMIT 1",
        (reservation.reserved_credential_id,),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_replacement_credential_collision")
```

The request query intentionally has no key, state, owner or expiry filter. Its
installation-plus-request ambiguity check catches both rows even when the schema's
three-column uniqueness would permit the same request under a second proof key
after an earlier terminal run. The owner unfinished index remains the final SQL
guard for concurrent distinct requests; writers are already serialized by the
existing UoW's `BEGIN IMMEDIATE`. Do not catch a uniqueness failure and silently
mint another run.

## 6. Complete repository methods

Add these methods to `SqlOwnerLockoutRepository`. Existing `load_in_uow`, `_snapshot`,
strict record parsers and the current candidate/factor validators remain unchanged.

```python
    async def require_reservation_scope_in_uow(self, scope: OwnerLockoutScope) -> int:
        if type(scope) is not OwnerLockoutScope:
            raise TypeError("owner_lockout_exact_scope_required")
        observed = await self._uow.run_sync(
            lambda tx: current_owner_projection_in_tx(
                tx, scope.household_id, scope.owner_subject_id
            )
        )
        if observed != (
            scope.owner_generation,
            scope.profile_version,
            scope.subject_authority_generation,
        ):
            raise PermissionError("owner_lockout_current_scope_changed")
        epoch = await self._uow.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT owner_admin_recovery_generation FROM owner_admin_recovery_epochs "
                    "WHERE household_id=? AND owner_subject_id=? LIMIT 2",
                    (scope.household_id, scope.owner_subject_id),
                )
                .scalars()
                .all()
            )
        )
        if len(epoch) != 1 or type(epoch[0]) is not int or epoch[0] < 1:
            raise PermissionError("owner_lockout_epoch_invalid")
        if epoch[0] >= MAX_GENERATION:
            raise PermissionError("owner_lockout_recovery_generation_overflow")
        return epoch[0]

    async def find_reservation_request_in_uow(
        self,
        *,
        installation_epoch_id: UUID,
        idempotency_key: UUID,
    ) -> OwnerLockoutRun | None:
        if any(
            type(value) is not UUID or value.int == 0
            for value in (installation_epoch_id, idempotency_key)
        ):
            raise TypeError("owner_lockout_exact_request_identifiers_required")
        rows = await self._uow.run_sync(
            partial(
                _reservation_requests_in_tx,
                installation_epoch_id=str(installation_epoch_id),
                idempotency_key=str(idempotency_key),
            )
        )
        if len(rows) > 1:
            raise PermissionError("owner_lockout_reservation_request_ambiguous")
        if not rows:
            return None
        observed = parse_run_columns(dict(rows[0]), self._authenticator)
        if (
            observed.scope.installation_epoch_id != str(installation_epoch_id)
            or observed.reservation.idempotency_key != str(idempotency_key)
        ):
            raise PermissionError("owner_lockout_reservation_request_mismatch")
        loaded = await self.load_in_uow(observed.run_id)
        if loaded != observed:
            raise PermissionError("owner_lockout_reservation_changed")
        return loaded

    async def require_reservation_bundle_in_uow(
        self, run: OwnerLockoutRun, *, now: datetime
    ) -> WebAuthnChallengeRecord:
        if type(run) is not OwnerLockoutRun or run.state not in {
            "reserved", "candidate_verified", "factors_consumed"
        }:
            raise PermissionError("owner_lockout_live_reservation_required")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_reservation_changed")
        await self.require_current_scope_in_uow(run, committed=False)
        timestamp = utc_storage(now)
        if not run.updated_at <= timestamp < run.reservation.expires_at:
            raise PermissionError("owner_lockout_original_deadline_elapsed")
        challenge = await self._uow.webauthn_challenges.find_open_by_id_in_uow(
            "owner_recovery", UUID(run.reservation.registration_challenge_id), now=now
        )
        if run.state == "reserved":
            self._challenges.require_reserved(challenge, run, self._authenticator, now=now)
        else:
            # Existing readers retain candidate collisions, exact prepare/final
            # binding equality and, for factors, actual producer/audit linkage.
            expected = (
                await self.require_factors_and_challenge_in_uow(run, now=now)
                if run.state == "factors_consumed"
                else await self._require_candidate_and_challenge_in_uow(run, now=now)
            )
            if expected != challenge:
                raise PermissionError("owner_lockout_challenge_readback_mismatch")
        return challenge

    async def insert_reserved_in_uow(
        self,
        run: OwnerLockoutRun,
        snapshot: RetirementSnapshot,
        challenge: WebAuthnChallengeRecord,
        *,
        now: datetime,
    ) -> OwnerLockoutRun:
        if (
            type(run) is not OwnerLockoutRun
            or type(snapshot) is not RetirementSnapshot
            or type(challenge) is not WebAuthnChallengeRecord
        ):
            raise TypeError("owner_lockout_exact_reservation_bundle_required")
        # Round-trip the complete run through its authenticated strict parser;
        # caller-created/model_copy instances are not a validation shortcut.
        values = run_columns(run)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.run.v1", values
        )
        validated = parse_run_columns(values, self._authenticator)
        if validated != run:
            raise PermissionError("owner_lockout_reservation_projection_mismatch")
        self._challenges.require_reserved(challenge, validated, self._authenticator, now=now)
        reservation = validated.reservation
        existing = await self.find_reservation_request_in_uow(
            installation_epoch_id=UUID(reservation.installation_epoch_id),
            idempotency_key=UUID(reservation.idempotency_key),
        )
        if existing is not None:
            # Replay belongs to the caller's authenticated lookup branch, not
            # this insertion primitive; no new key/scope bypass is possible.
            raise PermissionError("owner_lockout_reservation_request_exists")
        generation = await self.require_reservation_scope_in_uow(validated.scope)
        if generation != validated.recovery_generation_before:
            raise PermissionError("owner_lockout_recovery_generation_changed")
        await self._uow.run_sync(
            lambda tx: _require_reservation_ids_available_in_tx(tx, validated)
        )
        await self._uow.run_sync(
            lambda tx: _require_webauthn_challenge_slot(
                tx, household_id=UUID(reservation.household_id), now=now
            )
        )
        # This is deliberately before any INSERT. The new canonical challenge
        # must not become one of the run's frozen prior-authority members.
        fresh = await self.snapshot_prior_owner_authority_in_uow(
            validated.scope,
            run_id=validated.run_id,
            recovery_generation=validated.recovery_generation_before,
        )
        if fresh != snapshot:
            raise PermissionError("owner_lockout_prior_authority_changed")
        snapshot_values = {
            "run_id": str(validated.run_id),
            "members_json": fresh.canonical(),
            "member_count": len(fresh.members),
        }
        snapshot_values["integrity_key_id"], snapshot_values["integrity_hmac"] = (
            self._authenticator.seal(
                "auth.owner-lockout.retirement-snapshot.v1", snapshot_values
            )
        )
        if parse_snapshot_columns(snapshot_values, validated, self._authenticator) != fresh:
            raise PermissionError("owner_lockout_snapshot_link_mismatch")
        inserted = await self._uow.webauthn_challenges.insert_in_uow(challenge)
        if inserted != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_runs", values)
        )
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(
                tx, "owner_lockout_retirement_snapshots", snapshot_values
            )
        )
        loaded = await self.load_in_uow(validated.run_id)
        if loaded != validated or await self._snapshot(loaded) != fresh:
            raise PermissionError("owner_lockout_reservation_readback_mismatch")
        canonical = await self.require_reservation_bundle_in_uow(loaded, now=now)
        if canonical != challenge:
            raise PermissionError("owner_lockout_challenge_readback_mismatch")
        return loaded
```

The caller supplies only already locally constructed values to this internal method;
none of these APIs is a browser endpoint or evidence-accepting transport. The actual
WebAuthn options generator must run before it; the repository verifies the resulting
canonical challenge, immutable snapshot linkage and database state independently.

The new method deliberately has no hidden cleanup, commit, nested factory call,
candidate mutation or swallowed exception. Failure at any insertion/readback await
must roll back the **outer original writer**, using the same custody machinery as
the current recovery recorder. A repository return before the outer commit is not
a claim of durability.

## 7. Replay and epoch details the service must preserve

`find_reservation_request_in_uow` is an authenticated history lookup. It does not
filter by deadline or current epoch; filtering first would hide a prior request and
permit silent restart. `load_in_uow` already authenticates the run, snapshot and any
required receipt/qualification rows. Comparing scope, proof-key bytes/hash and
configured RP/origin is a **required caller operation**, since the query itself
deliberately accepts no browser key.

`require_reservation_bundle_in_uow` is a live continuation reader. Reserved,
candidate and factor states require the unchanged `recovery_generation_before`.
It authenticates the exact canonical challenge by ID and, where present, all
existing candidate/factor checks. It never advances revision, refreshes timestamps,
changes a key, regenerates options or consumes the challenge.

For `replacement_committed` or `replacement_login_verified`, the caller must not
invoke the live reader or insist that the old before-epoch is current. If it needs
to assert a **current** replaced scope, call existing
`require_current_scope_in_uow(run, committed=True)` (which requires the after-epoch).
If it asserts actual committed replacement effects, use the existing authenticated
committed-effects reader. Returning only an authenticated historical state does not
claim those effects remain current after a later recovery generation.

For `cancelled`, `expired` or `invalidated`, return the actual closed state without
options. Do not make successful historical lookup conditional on the old before-
epoch still being current: a legitimate later run may have advanced it. Such a
return is not authority to continue or a basis for candidate/factor production.

Call the new strict `< MAX_GENERATION` scope method only for **new** reservations.
Do not put it ahead of historical replay: an authentic replacement may have reached
`MAX_GENERATION`, and historical state retrieval must not attempt another increment.
Missing epochs deny; none is initialized here. Owner/profile/subject generations
are compared and never advanced by reservation.

The repository only receives one observation time. The service must re-read its
clock after all awaited readbacks and before commit/return, reject regression below
the sampled writer time, and enforce the original half-open reservation interval.
For an exact replay of a later live phase, preserve that phase's original candidate
and factor deadlines too; do not recast a progressed run as `reserved`. This mirrors
the existing recorder's post-await freshness discipline without a global clock
patch or a timestamp stored as new authority.

The live bundle reader is not an expiry-bypassing commit-outcome reconciler. If an
uncertain commit cannot be read back while its original interval remains live,
preserve the primary/uncertain outcome and do not substitute an earlier `now` to
obtain options. A separately designed authenticated historical challenge reader
could later prove past persistence, but is outside this narrow delta. In all cases
the original request UUID remains occupied; expiry does not authorize retrying its
insertion under a new key or challenge.

## 8. Focused source/runtime acceptance for ROOT

No runtime results are claimed here. The concrete checks for ROOT's implementation
are:

- New producer inserts exactly the three rows. Real options bind 32-byte challenge,
  configured loopback RP, SHA-256 owner handle, required UV and ES256. The snapshot
  excludes this new challenge; no epoch or identity generation changes.
- Authentic same-request replay returns byte-identical options, IDs, deadlines,
  revision and sealed rows, with no inserts; changed JWK/scope/RP/origin denies. A
  same installation/request under another key cannot evade lookup. If two authentic
  historical rows already share installation/request, lookup denies ambiguity.
- `require_reservation_scope_in_uow` denies missing, non-integer/nonpositive,
  duplicate or `>= MAX_GENERATION` epoch and changed current owner/profile/authority.
  Closed-enrollment scope mismatch is separately denied by the actual lease.
- A genuine ordinary challenge created after the first snapshot but before insertion
  makes the repeat snapshot differ; retain that real addition and add no bundle.
- Saturated 16-live-challenge quota denies without deleting expired or consumed rows.
  Expired unconsumed rows remain in frozen prior membership and survive a successful
  reservation too. Existing ordinary cleanup semantics remain unchanged.
- Fail after each actual challenge/run/snapshot insert and each authenticated
  readback: full snapshot equality after original rollback/release; no observer
  reads while the original is retained. Repeat with real task cancellation.
- Lost commit reply retains actual original outcome, no automatic re-insertion, and
  authenticated bundle readback only after terminal release in a new properly bound
  original. Different request/key/scope or partial/corrupted bundle is not success.
- Pending candidate/factor/finish regressions retain existing challenge hash, issue/
  expiry, HMAC, exact prepare/final binding, real factor rows/audits and freshness
  checks. Existing minimal seeded-candidate fixtures need no options rewrite.

This still does not produce a verified candidate, browser proof acceptance,
replacement, ordinary-login evidence or qualification. Those remain subsequent
internal components in the adopted design.
