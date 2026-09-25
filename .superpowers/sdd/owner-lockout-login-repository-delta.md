# Genuine login evidence — complete repository source delta

2026-09-24; proposed source only, **unimplemented/unexecuted**. ROOT owns Python edits and all runtime verification. This delta implements no factory, lease, commit, ordinary WebAuthn verifier, qualification, run transition or public surface. Apply alongside ROOT's records helpers and real-login coordinator, not as a substitute for either.

## Agreed records-helper contract

ROOT supplies `parse_login_evidence_columns(row, run, authenticator) -> OwnerLockoutLoginEvidenceV1` and `login_evidence_columns(evidence) -> dict[str, object]`. The latter returns precisely six unsigned columns: `admin_session_id`, `run_id`, `login_challenge_id`, `session_proof_key_sha256` (bytes), `authenticated_at`, `evidence_json` (canonical bytes). Repository adds the two integrity columns and seals `auth.owner-lockout.login-evidence.v1`.

The recorder accepts only the **original caller-side canonical** preflight credential/challenge and the newly constructed principal. Do not pass the sealed worker return from challenge consumption/counter update as those inputs. It verifies actual SQL rows independently. Fresh observation after its awaits and lease custody remain the coordinator's responsibility.

## 1. Port/import additions

In `apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py`, add `AdminSessionPrincipal` from `tuntun_contracts.policy`, `OwnerLockoutLoginEvidenceV1` to the records import, and `WebAuthnCredentialRecord` to the persistence import. Add these methods to `OwnerLockoutRepositoryPort`:

```python
    async def find_replacement_credential_in_uow(
        self, credential_id: UUID
    ) -> OwnerLockoutRun | None: ...

    async def record_login_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        principal: AdminSessionPrincipal,
        token_sha256: bytes,
        proof_public_key_p256_jwk_json: bytes,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1: ...
```

In `apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py`, add:

```python
import hashlib
from dataclasses import replace

from tuntun_contracts.policy import AdminSessionPrincipal
from tuntun_core.services.auth.dpop import canonicalize_p256_jwk_json
```

Extend its existing records import with `OwnerLockoutLoginEvidenceV1`, `login_evidence_columns`, `parse_login_evidence_columns`. Extend its existing persistence import with `WebAuthnCredentialRecord`. Do not import `owner_auth_repositories` (that would create an adapter cycle).

## 2. Narrow normal-login challenge authenticator

Add this method to the existing `OwnerLockoutChallengeVerifier` in `services/auth/owner_lockout_challenge.py`. It needs no new imports. This authenticates the original, unconsumed ordinary login record; the repository below separately proves that the actual stored row is its exact consumed projection. Existing recovery challenge methods are unchanged.

```python
    def require_login(
        self,
        challenge: WebAuthnChallengeRecord,
        run: OwnerLockoutRun,
        *,
        authenticated_at: datetime,
    ) -> None:
        if type(challenge) is not WebAuthnChallengeRecord or type(run) is not OwnerLockoutRun:
            raise TypeError("owner_lockout_exact_login_challenge_required")
        replacement = run.replacement
        if run.state not in {"replacement_committed", "replacement_login_verified"} or replacement is None:
            raise PermissionError("owner_lockout_replacement_not_committed")
        timestamp = utc_storage(authenticated_at)
        issued = utc_storage(challenge.issued_at)
        expires = utc_storage(challenge.expires_at)
        if (
            challenge.purpose != "login"
            or type(challenge.id) is not UUID
            or challenge.id.int == 0
            or challenge.household_id != UUID(run.scope.household_id)
            or challenge.access_mode != "loopback"
            or challenge.capability != "owner_admin"
            or challenge.rp_id != run.reservation.rp_id
            or challenge.origin != run.reservation.origin
            or type(challenge.owner_generation) is not int
            or challenge.owner_generation != run.scope.owner_generation
            or type(challenge.profile_version) is not int
            or challenge.profile_version != run.scope.profile_version
            or any(
                value is not None
                for value in (
                    challenge.subject_id,
                    challenge.credential_id,
                    challenge.prepared_mutation_id,
                    challenge.auth_grant_id,
                    challenge.admin_session_id,
                    challenge.idempotency_key,
                    challenge.session_version,
                    challenge.binding_json,
                    challenge.binding_hmac_key_id,
                    challenge.binding_hmac,
                    challenge.consumed_at,
                )
            )
            or not replacement.committed_at <= issued <= timestamp < expires
            or type(challenge.challenge_bytes) is not bytes
            or len(challenge.challenge_bytes) != 32
            or type(challenge.challenge_sha256) is not bytes
            or challenge.challenge_sha256 != hashlib.sha256(challenge.challenge_bytes).digest()
            or challenge.snapshot_hmac_key_id != self._key_id
            or type(challenge.snapshot_hmac) is not bytes
            or len(challenge.snapshot_hmac) != 32
        ):
            raise PermissionError("owner_lockout_login_challenge_mismatch")
        if not hmac.compare_digest(
            _challenge_snapshot_hmac(self._root, challenge), challenge.snapshot_hmac
        ):
            raise PermissionError("owner_lockout_challenge_snapshot_invalid")
        raw = challenge.public_key_options_json
        if type(raw) is not bytes or not 2 <= len(raw) <= 16384:
            raise PermissionError("owner_lockout_login_options_invalid")
        options = parse_bounded_json_value(
            raw, max_bytes=16384, max_depth=6, max_containers=64, max_structure_tokens=512
        )
        if (
            type(options) is not dict
            or options.get("challenge")
            != base64.urlsafe_b64encode(challenge.challenge_bytes).rstrip(b"=").decode("ascii")
            or options.get("rpId") != challenge.rp_id
            or options.get("userVerification") != "required"
        ):
            raise PermissionError("owner_lockout_login_options_invalid")
```

The timestamp check requires a post-replacement ordinary challenge valid at actual consumption. It does not test the expired recovery reservation/candidate deadline. The existing producer emits `rpId`, `userVerification="required"` and canonical URL-base64 challenge through `WebAuthnCeremonyVerifier.authentication_options`.

## 3. Fixed lookup/insert additions

Add only this pair to `_EVIDENCE_LOOKUPS`:

```python
        ("owner_lockout_runs", "reserved_credential_id"),
```

Add only this table entry to `_insert_evidence_in_tx`'s `allowed` mapping:

```python
        "owner_lockout_login_evidence": {
            "admin_session_id",
            "run_id",
            "login_challenge_id",
            "session_proof_key_sha256",
            "authenticated_at",
            "evidence_json",
            "integrity_key_id",
            "integrity_hmac",
        },
```

Do not broaden `_MEMBER_SPEC`, delete evidence, or add an UPSERT.

## 4. Complete fixed SQL reader and projection validators

Add these module-level helpers before `SqlOwnerLockoutRepository`. Every worker result is packed scalar data; construction and validation occur caller-side. There is exactly one initial proof row for a new ordinary session, and no DPoP replay yet. The existing schema has no separate retirement marker on these five tables: their actual `revoked_at`/`consumed_at` lifecycle and immutable retirement history supply that fact.

```python
def _login_rows_in_tx(
    tx: UnitOfWorkProtocol,
    *,
    credential_id: str,
    challenge_id: str,
    admin_session_id: str,
    token_sha256: bytes,
) -> PackedRows:
    authority_rows = tx.exec_driver_sql(
        "SELECT * FROM webauthn_session_authorities WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    proof_rows = tx.exec_driver_sql(
        "SELECT * FROM loopback_session_proofs WHERE admin_session_id=? LIMIT 2",
        (admin_session_id,),
    ).fetchall()
    if len(authority_rows) != 1 or len(proof_rows) != 1:
        raise PermissionError("owner_lockout_login_session_link_missing")
    proof = _scalar_row(proof_rows[0])
    if proof["token_sha256"] != token_sha256:
        raise PermissionError("owner_lockout_login_token_mismatch")
    if tx.exec_driver_sql(
        "SELECT 1 FROM loopback_dpop_replays WHERE token_sha256=? LIMIT 1",
        (token_sha256,),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_login_proof_already_used")
    rows = {
        "credential": _row_by_id_in_tx(tx, "webauthn_credentials", credential_id),
        "challenge": _row_by_id_in_tx(tx, "webauthn_challenges", challenge_id),
        "session": _row_by_id_in_tx(tx, "admin_sessions", admin_session_id),
        "authority": _scalar_row(authority_rows[0]),
        "proof": proof,
    }
    return tuple((name, _pack_row(row)) for name, row in sorted(rows.items()))


def _require_login_evidence_slot_in_tx(
    tx: UnitOfWorkProtocol, *, admin_session_id: str, login_challenge_id: str
) -> None:
    if tx.exec_driver_sql(
        "SELECT 1 FROM owner_lockout_login_evidence "
        "WHERE admin_session_id=? OR login_challenge_id=? LIMIT 1",
        (admin_session_id, login_challenge_id),
    ).fetchone() is not None:
        raise PermissionError("owner_lockout_login_evidence_conflict")


def _login_challenge_columns(
    challenge: WebAuthnChallengeRecord, authenticated_at: str
) -> dict[str, object]:
    # require_login established that every optional login binding is absent.
    return {
        "id": str(challenge.id),
        "purpose": "login",
        "challenge_bytes": challenge.challenge_bytes,
        "challenge_sha256": challenge.challenge_sha256,
        "public_key_options_json": challenge.public_key_options_json,
        "binding_json": None,
        "binding_hmac_key_id": None,
        "binding_hmac": None,
        "snapshot_hmac_key_id": challenge.snapshot_hmac_key_id,
        "snapshot_hmac": challenge.snapshot_hmac,
        "household_id": str(challenge.household_id),
        "subject_id": None,
        "credential_id": None,
        "prepared_mutation_id": None,
        "auth_grant_id": None,
        "admin_session_id": None,
        "idempotency_key": None,
        "access_mode": "loopback",
        "rp_id": challenge.rp_id,
        "origin": challenge.origin,
        "capability": "owner_admin",
        "owner_generation": challenge.owner_generation,
        "profile_version": challenge.profile_version,
        "session_version": None,
        "issued_at": utc_storage(challenge.issued_at),
        "expires_at": utc_storage(challenge.expires_at),
        "consumed_at": authenticated_at,
    }


def _require_login_rows(
    rows: Mapping[str, Mapping[str, object]],
    run: OwnerLockoutRun,
    *,
    credential: WebAuthnCredentialRecord,
    challenge: WebAuthnChallengeRecord,
    principal: AdminSessionPrincipal,
    token_sha256: bytes,
    proof_public_key_p256_jwk_json: bytes,
    now: datetime,
) -> None:
    candidate, replacement = run.candidate, run.replacement
    if candidate is None or replacement is None:
        raise PermissionError("owner_lockout_replacement_not_committed")
    timestamp = utc_storage(now)
    authenticated = utc_storage(principal.authenticated_at)
    canonical = candidate.canonical_record(
        run.reservation, parse_utc_storage(replacement.committed_at)
    )
    if (
        type(credential.sign_count) is not int
        or not canonical.sign_count <= credential.sign_count <= 4294967295
        or credential != replace(
            canonical, sign_count=credential.sign_count, last_used_at=credential.last_used_at
        )
        or (
            credential.last_used_at is not None
            and not replacement.committed_at <= utc_storage(credential.last_used_at) <= authenticated
        )
        or not run.updated_at <= authenticated <= timestamp
        or principal.household_id != UUID(run.scope.household_id)
        or principal.subject_id != UUID(run.scope.owner_subject_id)
        or principal.owner_generation != run.scope.owner_generation
        or principal.profile_version != run.scope.profile_version
        or principal.session_version != 1
        or principal.access_mode != "loopback"
        or not principal.authenticated_at <= now < principal.idle_expires_at
        or not now < principal.absolute_expires_at
    ):
        raise PermissionError("owner_lockout_login_authority_mismatch")
    count = rows["credential"]["sign_count"]
    if (
        type(count) is not int
        or not 0 <= count <= 4294967295
        or not ((count == 0 and credential.sign_count == 0) or count > credential.sign_count)
    ):
        raise PermissionError("owner_lockout_login_counter_mismatch")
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
        "last_used_at": authenticated,
        "revoked_at": None,
    }
    if rows["credential"] != expected_credential:
        raise PermissionError("owner_lockout_login_credential_mismatch")
    if rows["challenge"] != _login_challenge_columns(challenge, authenticated):
        raise PermissionError("owner_lockout_login_consumed_challenge_mismatch")
    expected_session: dict[str, object] = {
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
    }
    if rows["session"] != expected_session:
        raise PermissionError("owner_lockout_login_session_mismatch")
    if rows["authority"] != {
        "admin_session_id": str(principal.admin_session_id),
        "credential_id": str(canonical.id),
        "credential_version": 1,
        "created_at": authenticated,
    }:
        raise PermissionError("owner_lockout_login_session_authority_mismatch")
    nonce = rows["proof"]["current_nonce_sha256"]
    if type(nonce) is not bytes or len(nonce) != 32:
        raise PermissionError("owner_lockout_login_nonce_invalid")
    if rows["proof"] != {
        "token_sha256": token_sha256,
        "admin_session_id": str(principal.admin_session_id),
        "proof_public_key_p256_jwk_json": proof_public_key_p256_jwk_json,
        "current_nonce_sha256": nonce,
        "issued_at": authenticated,
        "nonce_issued_at": authenticated,
        "revoked_at": None,
    }:
        raise PermissionError("owner_lockout_login_proof_mismatch")
```

The nonce is checked as the single new session proof's actual initial 32-byte stored hash; this signature intentionally receives no raw nonce. The real login writer still owns generation/insertion/return of the nonce. No claim that merely storing its public key proves possession is made.

## 5. Complete repository methods

Add to `SqlOwnerLockoutRepository`. The reverse lookup deliberately authenticates matching records in every phase; the coordinator decides pending recording versus authenticated already-qualified ordinary login. Only zero actual matching rows returns `None`.

```python
    async def find_replacement_credential_in_uow(
        self, credential_id: UUID
    ) -> OwnerLockoutRun | None:
        if type(credential_id) is not UUID or credential_id.int == 0:
            raise TypeError("owner_lockout_exact_credential_id_required")
        row = await self._row(
            "owner_lockout_runs", "reserved_credential_id", str(credential_id), required=False
        )
        if row is None:
            return None
        observed = parse_run_columns(row, self._authenticator)
        if observed.reservation.reserved_credential_id != str(credential_id):
            raise PermissionError("owner_lockout_replacement_lookup_mismatch")
        loaded = await self.load_in_uow(observed.run_id)
        if loaded != observed:
            raise PermissionError("owner_lockout_run_changed")
        return loaded

    async def record_login_in_uow(
        self,
        run: OwnerLockoutRun,
        *,
        credential: WebAuthnCredentialRecord,
        challenge: WebAuthnChallengeRecord,
        principal: AdminSessionPrincipal,
        token_sha256: bytes,
        proof_public_key_p256_jwk_json: bytes,
        now: datetime,
    ) -> OwnerLockoutLoginEvidenceV1:
        if (
            type(run) is not OwnerLockoutRun
            or type(credential) is not WebAuthnCredentialRecord
            or type(challenge) is not WebAuthnChallengeRecord
            or type(principal) is not AdminSessionPrincipal
        ):
            raise TypeError("owner_lockout_exact_login_inputs_required")
        if (
            type(token_sha256) is not bytes
            or len(token_sha256) != 32
            or type(proof_public_key_p256_jwk_json) is not bytes
        ):
            raise TypeError("owner_lockout_exact_login_proof_inputs_required")
        if any(
            type(identifier) is not UUID or identifier.int == 0
            for identifier in (
                credential.id,
                challenge.id,
                principal.admin_session_id,
                principal.household_id,
                principal.subject_id,
            )
        ):
            raise TypeError("owner_lockout_exact_login_identifiers_required")
        if AdminSessionPrincipal.model_validate(principal.model_dump(mode="python"), strict=True) != principal:
            raise PermissionError("owner_lockout_login_principal_invalid")
        try:
            canonical_key = canonicalize_p256_jwk_json(proof_public_key_p256_jwk_json)
        except (TypeError, ValueError) as error:
            raise PermissionError("owner_lockout_login_proof_key_invalid") from error
        if canonical_key != proof_public_key_p256_jwk_json:
            raise PermissionError("owner_lockout_login_proof_key_not_canonical")
        timestamp = utc_storage(now)
        authenticated = utc_storage(principal.authenticated_at)
        replacement = run.replacement
        if (
            run.state != "replacement_committed"
            or run.revision != 4
            or run.candidate is None
            or run.binding is None
            or run.factors is None
            or replacement is None
            or run.closed_at is not None
            or run.close_reason is not None
        ):
            raise PermissionError("owner_lockout_login_pending_replacement_required")
        if (
            str(credential.id) != replacement.replacement_credential_id
            or not run.updated_at <= authenticated <= timestamp
        ):
            raise PermissionError("owner_lockout_login_run_link_mismatch")
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        # Includes current scope/after-epoch, immutable retirement history,
        # replacement public material and original replacement audit.
        # Historical mode permits this genuine new session and counter movement.
        await self.require_committed_effects_in_uow(run)
        self._challenges.require_login(challenge, run, authenticated_at=principal.authenticated_at)
        read_rows = partial(
            _login_rows_in_tx,
            credential_id=str(credential.id),
            challenge_id=str(challenge.id),
            admin_session_id=str(principal.admin_session_id),
            token_sha256=token_sha256,
        )
        before = await self._uow.run_sync(read_rows)
        rows = {name: dict(items) for name, items in before}
        _require_login_rows(
            rows,
            run,
            credential=credential,
            challenge=challenge,
            principal=principal,
            token_sha256=token_sha256,
            proof_public_key_p256_jwk_json=canonical_key,
            now=now,
        )
        evidence = OwnerLockoutLoginEvidenceV1.model_validate(
            {
                "schema_version": "tuntun.owner-lockout.login-evidence.v1",
                "run_id": str(run.run_id),
                "admin_session_id": rows["session"]["id"],
                "login_challenge_id": rows["challenge"]["id"],
                "replacement_credential_id": rows["credential"]["id"],
                "replacement_credential_id_sha256": _bytes_value(
                    rows["credential"]["credential_id_sha256"]
                ).hex(),
                "replacement_credential_version": rows["credential"]["credential_version"],
                "recovery_generation": replacement.recovery_generation_after,
                "session_proof_key_sha256": hashlib.sha256(
                    _bytes_value(rows["proof"]["proof_public_key_p256_jwk_json"])
                ).hexdigest(),
                "run_replacement_evidence_commitment": self._authenticator.commitment(
                    "auth.owner-lockout.replacement.v1", replacement.canonical()
                ),
                "authenticated_at": rows["session"]["authenticated_at"],
            },
            strict=True,
        )
        values = login_evidence_columns(evidence)
        values["integrity_key_id"], values["integrity_hmac"] = self._authenticator.seal(
            "auth.owner-lockout.login-evidence.v1", values
        )
        if parse_login_evidence_columns(values, run, self._authenticator) != evidence:
            raise PermissionError("owner_lockout_login_evidence_link_mismatch")
        await self._uow.run_sync(
            partial(
                _require_login_evidence_slot_in_tx,
                admin_session_id=evidence.admin_session_id,
                login_challenge_id=evidence.login_challenge_id,
            )
        )
        await self._uow.run_sync(
            lambda tx: _insert_evidence_in_tx(tx, "owner_lockout_login_evidence", values)
        )
        stored = await self._row(
            "owner_lockout_login_evidence", "admin_session_id", evidence.admin_session_id
        )
        loaded = parse_login_evidence_columns(stored, run, self._authenticator)
        if loaded != evidence or stored != values:
            raise PermissionError("owner_lockout_login_evidence_readback_mismatch")
        # The insertion must neither alter its authenticated run/retirement chain
        # nor mutate any of the actual login facts from which it was derived.
        await self.require_committed_effects_in_uow(run)
        after = await self._uow.run_sync(read_rows)
        if after != before:
            raise PermissionError("owner_lockout_login_authority_changed")
        _require_login_rows(
            {name: dict(items) for name, items in after},
            run,
            credential=credential,
            challenge=challenge,
            principal=principal,
            token_sha256=token_sha256,
            proof_public_key_p256_jwk_json=canonical_key,
            now=now,
        )
        if await self.load_in_uow(run.run_id) != run:
            raise PermissionError("owner_lockout_run_changed")
        return loaded
```

## Deliberate boundaries and integration obligations

- No code here updates the run or qualification table. No new evidence is recorded in phase 5; the coordinator authenticates the existing terminal chain and lets ordinary login continue without changing it.
- `require_committed_effects_in_uow` already calls `require_current_scope_in_uow(..., committed=True)`. Calling the historical effects validator is necessary but insufficient by itself: `_require_login_rows` supplies the additional current credential/session/proof checks, including version 1 and `revoked_at IS NULL`.
- The coordinator must bind/hold closed-enrollment custody for the exact original through positive terminal close and authenticate the actual installation scope. This repository cannot acquire/release the lease, and the DB's historic ownership projection is not a substitute for that authority.
- The coordinator passes original canonical inputs retained across genuine WebAuthn and verifies fresh monotonic writer time after these awaits. `now` here is an observation, not permission to change `authenticated_at` or `consumed_at`. The final live-session check must use that fresh observation; expired recovery reservation/candidate deadlines are irrelevant after replacement commit.
- The ordinary login challenge snapshot is fully authenticated and actual SQL projection must match every field, with only the expected consumption timestamp. Normal login has no recovery-generation challenge column. The after-generation comes from the authenticated run plus current epoch check.
- The proof key is compared to the actual newly stored canonical normal-session key, never to the recovery key. This evidence is not possession. First real DPoP verification remains the separate next component.
- Genuine assertion verification and exact counter CAS remain in the real auth service. This repository receives the pre-assertion count and checks the actual acceptable post-count/last-use; it does not claim to independently reverify the signature from an evidence row.
- No SQL worker returns a live/detached domain record that is subsequently compared as a dataclass; the new readers return scalar tuples only. The helper uses the exact current five-table schema, not a broad table-name or column-name API.
