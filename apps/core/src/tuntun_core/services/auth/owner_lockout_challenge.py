from __future__ import annotations

import base64
import hashlib
import hmac
from datetime import datetime
from uuid import UUID

from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import canonical_bytes, parse_bounded_json_value
from tuntun_core.services.auth.owner_lockout_records import (
    OwnerLockoutRecordAuthenticator,
    OwnerLockoutRun,
)
from tuntun_core.services.auth.owner_passkeys import _binding_hmac, _challenge_snapshot_hmac
from tuntun_core.services.auth.persistence import WebAuthnChallengeRecord
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage


class OwnerLockoutChallengeVerifier:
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
        if (
            run.state not in {"replacement_committed", "replacement_login_verified"}
            or replacement is None
        ):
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

    def __init__(self, *, binding_root: bytes, binding_key_id: str) -> None:
        if type(binding_root) is not bytes or len(binding_root) != 32:
            raise ValueError("owner_lockout_challenge_root_required")
        if type(binding_key_id) is not str or not 1 <= len(binding_key_id) <= 128:
            raise ValueError("owner_lockout_challenge_key_id_required")
        self._root, self._key_id = binding_root, binding_key_id

    def require_binding(self, raw: object, key_id: object, digest: object) -> ActionBinding:
        if type(raw) is not bytes or not 1 <= len(raw) <= 8192:
            raise PermissionError("owner_lockout_challenge_binding_invalid")
        parse_bounded_json_value(
            raw, max_bytes=8192, max_depth=4, max_containers=8, max_structure_tokens=128
        )
        binding = ActionBinding.model_validate_json(raw, strict=True)
        if (
            canonical_bytes(binding) != raw
            or key_id != self._key_id
            or type(digest) is not bytes
            or len(digest) != 32
            or not hmac.compare_digest(_binding_hmac(self._root, binding), digest)
        ):
            raise PermissionError("owner_lockout_challenge_binding_invalid")
        return binding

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
