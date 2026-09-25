from __future__ import annotations

import base64
import hashlib
import hmac
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, Literal, Protocol, Self
from uuid import UUID

from pydantic import AfterValidator, BaseModel, BeforeValidator, ConfigDict, Field, model_validator
from tuntun_contracts.actions import ActionBinding
from tuntun_contracts.base import (
    Commitment,
    canonical_bytes,
    canonical_mapping_bytes,
    parse_bounded_json_value,
)
from tuntun_core.services.auth.dpop import (
    _public_key_from_canonical_jwk,
    canonicalize_p256_jwk_json,
)
from tuntun_core.services.auth.owner_lockout_proof import OwnerLockoutProofScope
from tuntun_core.services.auth.persistence import WebAuthnCredentialRecord
from tuntun_core.services.identity.installation_ownership import OwnershipIntent
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

MAX_GENERATION = 9007199254740991  # existing canonical JSON's RFC 8785 safe integer ceiling


def _identifier(value: str) -> str:
    parsed = UUID(value)
    if parsed.int == 0 or str(parsed) != value:
        raise ValueError("owner_lockout_identifier_invalid")
    return value


def _utc(value: str) -> str:
    parsed = parse_utc_storage(value)
    if len(value) != 27 or len(value.encode("utf-8")) != 27 or utc_storage(parsed) != value:
        raise ValueError("owner_lockout_timestamp_invalid")
    return value


def _base64(value: str) -> str:
    raw = base64.b64decode(value, validate=True)
    if base64.b64encode(raw).decode("ascii") != value:
        raise ValueError("owner_lockout_base64_invalid")
    return value


def _version_one(value: object) -> int:
    if type(value) is not int or value != 1:
        raise ValueError("owner_lockout_credential_version_invalid")
    return value


Identifier = Annotated[str, Field(min_length=36, max_length=36), AfterValidator(_identifier)]
UtcText = Annotated[str, Field(min_length=27, max_length=27), AfterValidator(_utc)]
Digest = Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
Positive = Annotated[int, Field(ge=1, le=MAX_GENERATION)]
PublicBlob = Annotated[str, Field(min_length=4, max_length=16384), AfterValidator(_base64)]
VersionOne = Annotated[Literal[1], BeforeValidator(_version_one)]
Count = Annotated[int, Field(ge=0, le=4096)]


class StrictRecord(BaseModel):
    model_config = ConfigDict(frozen=True, strict=True, extra="forbid")

    def canonical(self) -> bytes:
        return canonical_mapping_bytes(self.model_dump(mode="json"))


class OwnerLockoutScope(StrictRecord):
    installation_epoch_id: Identifier
    installation_identity_commitment: Digest
    database_genesis_id: Identifier
    enrollment_closure_id: Identifier
    original_setup_request_id: None
    qualified_source_identity_commitment: Digest
    execution_provenance: Literal["installed_intact", "offline_fixture"]
    household_id: Identifier
    owner_subject_id: Identifier
    owner_generation: Positive
    profile_version: Positive
    subject_authority_generation: Positive


class RetirementCounts(StrictRecord):
    webauthn_credentials: Count
    auth_credentials: Count
    admin_sessions: Count
    loopback_session_proofs: Count
    lan_admin_sessions: Count
    webauthn_challenges: Count
    authentication_challenges: Count
    authentication_grants: Count
    local_presence_receipts: Count
    prepared_mutations: Count
    action_proposals: Count

    @model_validator(mode="after")
    def aggregate_bound(self) -> Self:
        if sum(self.model_dump().values()) > 4096:
            raise ValueError("owner_lockout_member_limit_exceeded")
        return self

    @classmethod
    def from_members(cls, members: Iterable[RetirementMember]) -> Self:
        counts = dict.fromkeys(cls.model_fields, 0)
        for member in members:
            if member.kind not in counts:
                raise ValueError("owner_lockout_member_kind_invalid")
            counts[member.kind] += 1
        return cls.model_validate(counts, strict=True)


class RetirementIntent(StrictRecord):
    snapshot_run_id: Identifier
    snapshot_commitment: Digest
    counts: RetirementCounts


class OwnerLockoutReservationV1(OwnerLockoutScope):
    schema_version: Literal["tuntun.owner-lockout.reservation.v1"]
    run_id: Identifier
    idempotency_key: Identifier
    recovery_generation_before: Positive
    recovery_generation_after: Positive
    browser_proof_public_key_p256_jwk_json: str
    browser_proof_key_sha256: Digest
    reserved_credential_id: Identifier
    registration_challenge_id: Identifier
    rp_id: Annotated[str, Field(min_length=1, max_length=253)]
    origin: Annotated[str, Field(min_length=1, max_length=512)]
    capability: Literal["owner_admin"]
    user_handle_b64: PublicBlob
    retirement_intent: RetirementIntent
    created_at: UtcText
    expires_at: UtcText

    @model_validator(mode="after")
    def exact_reservation(self) -> Self:
        key = self.browser_proof_public_key_p256_jwk_json.encode("utf-8")
        if canonicalize_p256_jwk_json(key) != key:
            raise ValueError("owner_lockout_key_noncanonical")
        _public_key_from_canonical_jwk(key)
        if hashlib.sha256(key).hexdigest() != self.browser_proof_key_sha256:
            raise ValueError("owner_lockout_key_hash_mismatch")
        if self.recovery_generation_after != self.recovery_generation_before + 1:
            raise ValueError("owner_lockout_epoch_invalid")
        created, expires = parse_utc_storage(self.created_at), parse_utc_storage(self.expires_at)
        if not created < expires <= created + timedelta(seconds=120):
            raise ValueError("owner_lockout_deadline_invalid")
        if self.retirement_intent.snapshot_run_id != self.run_id:
            raise ValueError("owner_lockout_snapshot_run_mismatch")
        if len(base64.b64decode(self.user_handle_b64)) > 64:
            raise ValueError("owner_lockout_user_handle_invalid")
        return self


class OwnerLockoutCandidateV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.candidate.v1"]
    run_id: Identifier
    reservation_commitment: Digest
    credential_id_bytes_b64: PublicBlob
    credential_id_sha256: Digest
    public_key_cose_b64: PublicBlob
    public_key_sha256: Digest
    user_handle_b64: PublicBlob
    initial_sign_count: Annotated[int, Field(ge=0, le=4294967295)]
    transports: tuple[Literal["ble", "hybrid", "internal", "nfc", "usb"], ...]
    aaguid: Annotated[str, Field(min_length=36, max_length=36)]
    attestation_format: Annotated[str, Field(min_length=1, max_length=32)]
    device_type: Literal["single_device", "multi_device"]
    backed_up: bool
    rp_id: Annotated[str, Field(min_length=1, max_length=253)]
    origin: Annotated[str, Field(min_length=1, max_length=512)]
    capability: Literal["owner_admin"]
    credential_version: VersionOne
    registration_challenge_id: Identifier
    registration_challenge_sha256: Digest
    attestation_request_commitment: Digest
    verified_at: UtcText
    expires_at: UtcText

    @model_validator(mode="after")
    def exact_public_material(self) -> Self:
        credential = base64.b64decode(self.credential_id_bytes_b64)
        public = base64.b64decode(self.public_key_cose_b64)
        if not 1 <= len(credential) <= 1024 or not 1 <= len(public) <= 4096:
            raise ValueError("owner_lockout_candidate_size_invalid")
        if hashlib.sha256(credential).hexdigest() != self.credential_id_sha256:
            raise ValueError("owner_lockout_credential_hash_mismatch")
        if hashlib.sha256(public).hexdigest() != self.public_key_sha256:
            raise ValueError("owner_lockout_public_key_hash_mismatch")
        if not 1 <= len(base64.b64decode(self.user_handle_b64)) <= 64:
            raise ValueError("owner_lockout_user_handle_invalid")
        if len(self.transports) > 5 or len(set(self.transports)) != len(self.transports):
            raise ValueError("owner_lockout_transports_invalid")
        if str(UUID(self.aaguid)) != self.aaguid:
            raise ValueError("owner_lockout_aaguid_invalid")
        if self.verified_at >= self.expires_at:
            raise ValueError("owner_lockout_candidate_time_invalid")
        return self

    def canonical_record(
        self, reservation: OwnerLockoutReservationV1, now: datetime
    ) -> WebAuthnCredentialRecord:
        return WebAuthnCredentialRecord(
            id=UUID(reservation.reserved_credential_id),
            household_id=UUID(reservation.household_id),
            subject_id=UUID(reservation.owner_subject_id),
            capability="owner_admin",
            credential_id_bytes=base64.b64decode(self.credential_id_bytes_b64),
            credential_id_sha256=bytes.fromhex(self.credential_id_sha256),
            public_key_cose=base64.b64decode(self.public_key_cose_b64),
            user_handle=base64.b64decode(self.user_handle_b64),
            sign_count=self.initial_sign_count,
            transports=self.transports,
            rp_id=self.rp_id,
            origin=self.origin,
            owner_generation=reservation.owner_generation,
            profile_version=reservation.profile_version,
            credential_version=1,
            aaguid=self.aaguid,
            attestation_format=self.attestation_format,
            device_type=self.device_type,
            backed_up=self.backed_up,
            created_at=now,
            last_used_at=None,
            revoked_at=None,
        )


class OwnerLockoutFactorEvidenceV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.factors.v1"]
    run_id: Identifier
    binding_commitment: Digest
    pin_grant_id: Identifier
    pin_credential_id: Identifier
    pin_credential_version: Positive
    presence_receipt_id: Identifier
    recovery_code_credential_id: Identifier
    recovery_code_credential_version: Positive
    recovery_challenge_id: Identifier
    recovery_grant_id: Identifier
    code_consumed_audit_event_id: Identifier
    grant_issued_audit_event_id: Identifier
    consumed_at: UtcText
    recovery_grant_expires_at: UtcText

    @model_validator(mode="after")
    def factor_time(self) -> Self:
        if self.consumed_at >= self.recovery_grant_expires_at:
            raise ValueError("owner_lockout_factor_time_invalid")
        if self.pin_grant_id == self.recovery_grant_id:
            raise ValueError("owner_lockout_factor_identity_invalid")
        return self


class OwnerLockoutReplacementEvidenceV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.replacement.v1"]
    run_id: Identifier
    binding_commitment: Digest
    replacement_credential_id: Identifier
    replacement_credential_id_sha256: Digest
    replacement_public_key_sha256: Digest
    replacement_credential_version: VersionOne
    recovery_generation_after: Positive
    retirement_receipt_id: Identifier
    retirement_receipt_commitment: Digest
    replacement_audit_event_id: Identifier
    enrollment_closure_id: Identifier
    committed_at: UtcText


class OwnerLockoutLoginEvidenceV1(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.login-evidence.v1"]
    run_id: Identifier
    admin_session_id: Identifier
    login_challenge_id: Identifier
    replacement_credential_id: Identifier
    replacement_credential_id_sha256: Digest
    replacement_credential_version: VersionOne
    recovery_generation: Positive
    session_proof_key_sha256: Digest
    run_replacement_evidence_commitment: Digest
    authenticated_at: UtcText


class OwnerLockoutQualificationV1(OwnerLockoutScope):
    schema_version: Literal["tuntun.owner-lockout.qualification.v1"]
    receipt_id: Identifier
    run_id: Identifier
    recovery_generation: Positive
    replacement_credential_id: Identifier
    replacement_credential_id_sha256: Digest
    replacement_public_key_sha256: Digest
    replacement_credential_version: VersionOne
    rp_id: Annotated[str, Field(min_length=1, max_length=253)]
    origin: Annotated[str, Field(min_length=1, max_length=512)]
    recovery_proof_key_sha256: Digest
    login_proof_key_sha256: Digest
    login_proof_jti_sha256: Digest
    login_proof_verified_at: UtcText
    binding_commitment: Digest
    factor_evidence_commitment: Digest
    replacement_evidence_commitment: Digest
    retirement_receipt_id: Identifier
    retirement_receipt_commitment: Digest
    login_challenge_id: Identifier
    login_admin_session_id: Identifier
    login_audit_event_id: Identifier
    qualified_at: UtcText

    @model_validator(mode="after")
    def exact_proof_time(self) -> Self:
        if self.qualified_at != self.login_proof_verified_at:
            raise ValueError("owner_lockout_qualification_proof_time_mismatch")
        return self


RetirementKind = Literal[
    "webauthn_credentials",
    "auth_credentials",
    "admin_sessions",
    "loopback_session_proofs",
    "lan_admin_sessions",
    "webauthn_challenges",
    "authentication_challenges",
    "authentication_grants",
    "local_presence_receipts",
    "prepared_mutations",
    "action_proposals",
]


class RetirementMember(StrictRecord):
    kind: RetirementKind
    locator: Annotated[str, Field(min_length=36, max_length=64)]
    authority_version: Positive | None
    projection_commitment: Digest
    immutable_projection_commitment: Digest
    lifecycle: Annotated[str, Field(min_length=1, max_length=32)]

    @model_validator(mode="after")
    def exact_locator_and_version(self) -> Self:
        if self.kind == "loopback_session_proofs":
            if len(self.locator) != 64 or any(c not in "0123456789abcdef" for c in self.locator):
                raise ValueError("owner_lockout_member_locator_invalid")
        else:
            _identifier(self.locator)
        versioned = self.kind in {
            "webauthn_credentials",
            "auth_credentials",
            "admin_sessions",
            "prepared_mutations",
            "action_proposals",
        }
        if versioned != (self.authority_version is not None):
            raise ValueError("owner_lockout_member_version_invalid")
        allowed = {
            "webauthn_credentials": {"live", "retired"},
            "auth_credentials": {"live", "retired"},
            "admin_sessions": {"live", "retired"},
            "loopback_session_proofs": {"live", "retired"},
            "lan_admin_sessions": {"live", "retired"},
            "webauthn_challenges": {"open", "consumed"},
            "authentication_challenges": {"open", "verified", "denied", "expired"},
            "authentication_grants": {"live", "retired"},
            "local_presence_receipts": {"open", "consumed"},
            "prepared_mutations": {"open", "external_pending", "executed", "expired"},
            "action_proposals": {"pending", "executed", "expired"},
        }
        if self.lifecycle not in allowed[self.kind]:
            raise ValueError("owner_lockout_member_lifecycle_invalid")
        return self


class RetirementSnapshot(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.retirement-snapshot.v1"]
    run_id: Identifier
    scope: OwnerLockoutScope
    recovery_generation: Positive
    members: tuple[RetirementMember, ...]
    preserved_owner_state_commitment: Digest

    @model_validator(mode="after")
    def bounded_unique_sorted_members(self) -> Self:
        keys = [(item.kind, item.locator) for item in self.members]
        if len(keys) > 4096 or keys != sorted(keys) or len(set(keys)) != len(keys):
            raise ValueError("owner_lockout_members_invalid")
        return self


class RetirementReceipt(StrictRecord):
    schema_version: Literal["tuntun.owner-lockout.retirement-receipt.v1"]
    receipt_id: Identifier
    run_id: Identifier
    snapshot_commitment: Digest
    recovery_generation_before: Positive
    recovery_generation_after: Positive
    retired_at: UtcText
    before: tuple[RetirementMember, ...]
    after: tuple[RetirementMember, ...]
    consumed_recovery_grant_id: Identifier
    consumed_recovery_challenge_id: Identifier
    preserved_owner_state_commitment: Digest

    @model_validator(mode="after")
    def exact_member_pair(self) -> Self:
        before = [(member.kind, member.locator) for member in self.before]
        after = [(member.kind, member.locator) for member in self.after]
        if before != after or before != sorted(before) or len(set(before)) != len(before):
            raise ValueError("owner_lockout_receipt_members_invalid")
        if (
            len(before) > 4096
            or self.recovery_generation_after != self.recovery_generation_before + 1
        ):
            raise ValueError("owner_lockout_receipt_epoch_invalid")
        return self


class RetirementSelection(StrictRecord):
    """Ephemeral exact selection, never a replacement for the frozen snapshot."""

    snapshot: RetirementSnapshot
    before: tuple[RetirementMember, ...]

    @model_validator(mode="after")
    def exact_sorted_superset(self) -> Self:
        keys = [(member.kind, member.locator) for member in self.before]
        frozen = {(member.kind, member.locator): member for member in self.snapshot.members}
        if len(keys) > 4096 or keys != sorted(keys) or len(set(keys)) != len(keys):
            raise ValueError("owner_lockout_selection_members_invalid")
        observed = {(member.kind, member.locator): member for member in self.before}
        if not frozen.keys() <= observed.keys() or any(
            observed[key] != value for key, value in frozen.items()
        ):
            raise ValueError("owner_lockout_selection_snapshot_changed")
        if len(observed) != len(frozen) + 6:
            raise ValueError("owner_lockout_selection_run_artifacts_invalid")
        return self


def parse_record[RecordT: StrictRecord](kind: type[RecordT], raw: object, maximum: int) -> RecordT:
    if type(raw) is not bytes or not 1 <= len(raw) <= maximum:
        raise PermissionError("owner_lockout_record_size_invalid")
    # Bounded parse precedes Pydantic. JSON mode intentionally accepts arrays as
    # immutable tuple fields, but strict scalar parsing still rejects coercion.
    parse_bounded_json_value(
        raw,
        max_bytes=maximum,
        max_depth=12,
        max_containers=16384,
        max_structure_tokens=65536,
    )
    record = kind.model_validate_json(raw, strict=True)
    if record.canonical() != raw:
        raise PermissionError("owner_lockout_record_noncanonical")
    return record


def require_retirement_capacity(snapshot: RetirementSnapshot) -> None:
    """Pre-factor capacity only; synthetic placeholders grant no authority."""
    # Six distinct run-owned artifact slots are reserved even when an actual
    # factor producer later reuses a row already in the frozen prior set.
    additions = (
        "webauthn_challenges",
        "authentication_challenges",
        "authentication_grants",
        "local_presence_receipts",
        "authentication_challenges",
        "authentication_grants",
    )
    if len(snapshot.members) + len(additions) > 4096:
        raise PermissionError("owner_lockout_retirement_capacity_exceeded")
    longest_lifecycle = {
        "webauthn_credentials": "retired",
        "auth_credentials": "retired",
        "admin_sessions": "retired",
        "loopback_session_proofs": "retired",
        "lan_admin_sessions": "retired",
        "webauthn_challenges": "consumed",
        "authentication_challenges": "verified",
        "authentication_grants": "retired",
        "local_presence_receipts": "consumed",
        "prepared_mutations": "external_pending",
        "action_proposals": "executed",
    }

    def upper_member(kind: str, locator: str, version: int | None) -> dict[str, object]:
        return {
            "kind": kind,
            "locator": locator,
            "authority_version": None if version is None else MAX_GENERATION,
            "projection_commitment": "f" * 64,
            "immutable_projection_commitment": "f" * 64,
            "lifecycle": longest_lifecycle[kind],
        }

    upper = [
        upper_member(item.kind, item.locator, item.authority_version) for item in snapshot.members
    ]
    upper.extend(
        upper_member(kind, str(UUID(int=index + 1)), None) for index, kind in enumerate(additions)
    )
    # IDs/hash/time widths are fixed by strict records. Maximum canonical
    # version widths and longest per-kind lifecycle strings bound both sides.
    upper_receipt = {
        "schema_version": "tuntun.owner-lockout.retirement-receipt.v1",
        "receipt_id": str(UUID(int=1)),
        "run_id": snapshot.run_id,
        "snapshot_commitment": "f" * 64,
        "recovery_generation_before": MAX_GENERATION,
        "recovery_generation_after": MAX_GENERATION,
        "retired_at": "2026-09-24T00:00:00.000000Z",
        "before": upper,
        "after": upper,
        "consumed_recovery_grant_id": str(UUID(int=1)),
        "consumed_recovery_challenge_id": str(UUID(int=1)),
        "preserved_owner_state_commitment": "f" * 64,
    }
    try:
        for raw in (snapshot.canonical(), canonical_mapping_bytes(upper_receipt)):
            parse_bounded_json_value(
                raw,
                max_bytes=1048576,
                max_depth=12,
                max_containers=16384,
                max_structure_tokens=65536,
            )
    except ValueError as error:
        raise PermissionError("owner_lockout_retirement_capacity_exceeded") from error


def authenticated_projection(values: Mapping[str, object]) -> bytes:
    result: dict[str, object] = {}
    for key, value in values.items():
        if type(key) is not str:
            raise TypeError("owner_lockout_projection_key_invalid")
        if type(value) is bytes:
            result[key] = {"blob_b64": base64.b64encode(value).decode("ascii")}
        elif value is None or type(value) in {str, int}:
            result[key] = value
        else:
            raise TypeError("owner_lockout_projection_scalar_invalid")
    return canonical_mapping_bytes(result)


class PrivateCommitmentsPort(Protocol):
    def commit_private(self, purpose: str, payload: bytes) -> Commitment: ...


class OwnerLockoutRecordAuthenticator:
    def __init__(self, commitments: PrivateCommitmentsPort) -> None:
        if not callable(getattr(commitments, "commit_private", None)):
            raise TypeError("owner_lockout_commitments_required")
        self._commitments = commitments

    def seal(self, purpose: str, values: Mapping[str, object]) -> tuple[str, bytes]:
        commitment = self._commitments.commit_private(purpose, authenticated_projection(values))
        return commitment.key_id, base64.b64decode(commitment.value_b64, validate=True)

    def require(self, purpose: str, row: Mapping[str, object]) -> None:
        values = dict(row)
        key_id = values.pop("integrity_key_id")
        digest = values.pop("integrity_hmac")
        expected_key, expected = self.seal(purpose, values)
        if (
            type(key_id) is not str
            or key_id != expected_key
            or type(digest) is not bytes
            or len(digest) != 32
            or not hmac.compare_digest(digest, expected)
        ):
            raise PermissionError("owner_lockout_record_authentication_failed")

    def commitment(self, purpose: str, raw: bytes) -> str:
        value = self._commitments.commit_private(purpose, raw)
        return base64.b64decode(value.value_b64, validate=True).hex()

    def parameter_commitment(self, raw: bytes) -> Commitment:
        return self._commitments.commit_private("action.parameters", raw)


RunState = Literal[
    "reserved",
    "candidate_verified",
    "factors_consumed",
    "replacement_committed",
    "replacement_login_verified",
    "cancelled",
    "expired",
    "invalidated",
]
_RUN_COLUMNS = (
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
)


def replacement_parameters(
    reservation: OwnerLockoutReservationV1, candidate: OwnerLockoutCandidateV1
) -> bytes:
    return canonical_mapping_bytes(
        {
            "schema_version": "tuntun.owner-lockout.replace-parameters.v1",
            "reservation": reservation.model_dump(mode="json"),
            "candidate": candidate.model_dump(mode="json"),
        }
    )


class OwnerLockoutRun(StrictRecord):
    reservation: OwnerLockoutReservationV1
    candidate: OwnerLockoutCandidateV1 | None
    binding: ActionBinding | None
    factors: OwnerLockoutFactorEvidenceV1 | None
    replacement: OwnerLockoutReplacementEvidenceV1 | None
    state: RunState
    revision: Positive
    updated_at: UtcText
    closed_at: UtcText | None
    close_reason: (
        Literal["user_cancelled", "deadline_elapsed", "authority_changed", "superseded"] | None
    )

    @property
    def scope(self) -> OwnerLockoutScope:
        values = self.reservation.model_dump(mode="python")
        return OwnerLockoutScope.model_validate(
            {name: values[name] for name in OwnerLockoutScope.model_fields},
            strict=True,
        )

    @property
    def run_id(self) -> UUID:
        return UUID(self.reservation.run_id)

    @property
    def recovery_generation_before(self) -> int:
        return self.reservation.recovery_generation_before

    @property
    def recovery_grant_id(self) -> UUID:
        if self.factors is None:
            raise PermissionError("owner_lockout_factors_required")
        return UUID(self.factors.recovery_grant_id)

    @model_validator(mode="after")
    def phase_shape(self) -> Self:
        candidate, binding, factors, replacement = (
            self.candidate,
            self.binding,
            self.factors,
            self.replacement,
        )
        if (candidate is None) != (binding is None) or (factors is not None and candidate is None):
            raise ValueError("owner_lockout_phase_shape_invalid")
        if replacement is not None and factors is None:
            raise ValueError("owner_lockout_phase_shape_invalid")
        closed = self.state in {"cancelled", "expired", "invalidated"}
        if closed != (self.closed_at is not None) or closed != (self.close_reason is not None):
            raise ValueError("owner_lockout_close_shape_invalid")
        if self.updated_at < self.reservation.created_at:
            raise ValueError("owner_lockout_updated_time_invalid")
        if closed:
            reached = 1 + int(candidate is not None) + int(factors is not None)
            if (
                replacement is not None
                or self.revision != reached + 1
                or self.closed_at != self.updated_at
            ):
                raise ValueError("owner_lockout_closed_phase_invalid")
        else:
            expected = {
                "reserved": (1, False, False, False),
                "candidate_verified": (2, True, False, False),
                "factors_consumed": (3, True, True, False),
                "replacement_committed": (4, True, True, True),
                "replacement_login_verified": (5, True, True, True),
            }[self.state]
            actual = (
                self.revision,
                candidate is not None,
                factors is not None,
                replacement is not None,
            )
            if actual != expected:
                raise ValueError("owner_lockout_state_revision_invalid")
        return self

    def finish_proof_scope(self) -> OwnerLockoutProofScope:
        if self.candidate is None or self.binding is None or self.factors is None:
            raise PermissionError("owner_lockout_factors_required")
        immutable = canonical_mapping_bytes(
            {
                "reservation": self.reservation.model_dump(mode="json"),
                "candidate": self.candidate.model_dump(mode="json"),
                "binding": self.binding.model_dump(mode="json"),
                "factors": self.factors.model_dump(mode="json"),
            }
        )
        return OwnerLockoutProofScope(
            self.run_id,
            hashlib.sha256(b"tuntun.owner-lockout.finish-intent.v1\x00" + immutable).digest(),
            self.reservation.browser_proof_public_key_p256_jwk_json.encode("utf-8"),
        )


def require_pending_finish_time(
    run: OwnerLockoutRun,
    now: datetime,
    *,
    consumed_at: datetime | None = None,
) -> None:
    if run.state != "factors_consumed" or run.candidate is None or run.factors is None:
        raise PermissionError("owner_lockout_factors_required")
    timestamp = utc_storage(now)
    if (
        not run.reservation.created_at <= timestamp < run.reservation.expires_at
        or not run.candidate.verified_at <= timestamp < run.candidate.expires_at
        or not run.factors.consumed_at <= timestamp < run.factors.recovery_grant_expires_at
        or (consumed_at is not None and now < consumed_at)
    ):
        raise PermissionError("owner_lockout_original_deadline_elapsed")


@dataclass(frozen=True, slots=True)
class OwnerLockoutRunView:
    run_id: UUID
    state: RunState
    revision: int
    replacement_credential_id: UUID | None
    retirement_receipt_id: UUID | None


def run_view(run: OwnerLockoutRun) -> OwnerLockoutRunView:
    replacement = run.replacement
    return OwnerLockoutRunView(
        run.run_id,
        run.state,
        run.revision,
        None if replacement is None else UUID(replacement.replacement_credential_id),
        None if replacement is None else UUID(replacement.retirement_receipt_id),
    )


def run_columns(run: OwnerLockoutRun) -> dict[str, object]:
    reservation = run.reservation
    return {
        "id": reservation.run_id,
        "idempotency_key": reservation.idempotency_key,
        "installation_epoch_id": reservation.installation_epoch_id,
        "household_id": reservation.household_id,
        "owner_subject_id": reservation.owner_subject_id,
        "owner_generation": reservation.owner_generation,
        "profile_version": reservation.profile_version,
        "subject_authority_generation": reservation.subject_authority_generation,
        "recovery_generation_before": reservation.recovery_generation_before,
        "recovery_generation_after": reservation.recovery_generation_after,
        "browser_proof_key_sha256": bytes.fromhex(reservation.browser_proof_key_sha256),
        "reserved_credential_id": reservation.reserved_credential_id,
        "registration_challenge_id": reservation.registration_challenge_id,
        "reservation_json": reservation.canonical(),
        "candidate_json": None if run.candidate is None else run.candidate.canonical(),
        "binding_json": None if run.binding is None else canonical_bytes(run.binding),
        "recovery_grant_id": None if run.factors is None else run.factors.recovery_grant_id,
        "factor_evidence_json": None if run.factors is None else run.factors.canonical(),
        "replacement_evidence_json": None
        if run.replacement is None
        else run.replacement.canonical(),
        "state": run.state,
        "revision": run.revision,
        "created_at": reservation.created_at,
        "expires_at": reservation.expires_at,
        "updated_at": run.updated_at,
        "closed_at": run.closed_at,
        "close_reason": run.close_reason,
    }


def _require_phase_links(
    run: OwnerLockoutRun, authenticator: OwnerLockoutRecordAuthenticator
) -> None:
    reservation, candidate, binding = run.reservation, run.candidate, run.binding
    if candidate is None:
        return
    if (
        candidate.run_id != reservation.run_id
        or candidate.reservation_commitment
        != authenticator.commitment("auth.owner-lockout.reservation.v1", reservation.canonical())
        or candidate.rp_id != reservation.rp_id
        or candidate.origin != reservation.origin
        or candidate.user_handle_b64 != reservation.user_handle_b64
        or candidate.registration_challenge_id != reservation.registration_challenge_id
        or not reservation.created_at <= candidate.verified_at <= run.updated_at
        or not candidate.verified_at < candidate.expires_at <= reservation.expires_at
    ):
        raise PermissionError("owner_lockout_candidate_link_mismatch")
    expected_handle = hashlib.sha256(
        (
            f"{reservation.household_id}:{reservation.owner_subject_id}:"
            f"{reservation.owner_generation}:{reservation.profile_version}"
        ).encode("ascii")
    ).digest()
    if base64.b64decode(reservation.user_handle_b64) != expected_handle:
        raise PermissionError("owner_lockout_user_handle_mismatch")
    if (
        binding is None
        or binding.action_name != "credential.owner_lockout.replace"
        or binding.resource_type != "credential"
        or binding.resource_id != UUID(reservation.reserved_credential_id)
        or binding.household_id != UUID(reservation.household_id)
        or binding.subject_id != UUID(reservation.owner_subject_id)
        or binding.idempotency_key != UUID(reservation.idempotency_key)
    ):
        raise PermissionError("owner_lockout_binding_link_mismatch")
    expected = authenticator.parameter_commitment(replacement_parameters(reservation, candidate))
    if binding.parameter_commitment != expected:
        raise PermissionError("owner_lockout_candidate_parameter_mismatch")
    commitment = authenticator.commitment("auth.owner-lockout.binding.v1", canonical_bytes(binding))
    factors = run.factors
    if factors is None:
        return
    if (
        factors.run_id != reservation.run_id
        or factors.binding_commitment != commitment
        or not candidate.verified_at <= factors.consumed_at <= run.updated_at
        or factors.consumed_at >= candidate.expires_at
        or parse_utc_storage(factors.recovery_grant_expires_at)
        > parse_utc_storage(factors.consumed_at) + timedelta(seconds=120)
    ):
        raise PermissionError("owner_lockout_factor_link_mismatch")
    replacement = run.replacement
    if replacement is None:
        return
    if (
        replacement.run_id != reservation.run_id
        or replacement.binding_commitment != commitment
        or replacement.replacement_credential_id != reservation.reserved_credential_id
        or replacement.replacement_credential_id_sha256 != candidate.credential_id_sha256
        or replacement.replacement_public_key_sha256 != candidate.public_key_sha256
        or replacement.recovery_generation_after != reservation.recovery_generation_after
        or replacement.enrollment_closure_id != reservation.enrollment_closure_id
        or not factors.consumed_at <= replacement.committed_at <= run.updated_at
        or replacement.committed_at >= min(candidate.expires_at, factors.recovery_grant_expires_at)
        or (run.state == "replacement_committed" and replacement.committed_at != run.updated_at)
    ):
        raise PermissionError("owner_lockout_replacement_link_mismatch")


def parse_run_columns(
    row: Mapping[str, object], authenticator: OwnerLockoutRecordAuthenticator
) -> OwnerLockoutRun:
    if set(row) != set(_RUN_COLUMNS):
        raise PermissionError("owner_lockout_run_columns_invalid")
    authenticator.require("auth.owner-lockout.run.v1", row)

    def optional[RecordT: StrictRecord](
        kind: type[RecordT], name: str, limit: int
    ) -> RecordT | None:
        return None if row[name] is None else parse_record(kind, row[name], limit)

    binding = None
    if row["binding_json"] is not None:
        raw = row["binding_json"]
        if type(raw) is not bytes or not 1 <= len(raw) <= 8192:
            raise PermissionError("owner_lockout_binding_invalid")
        parse_bounded_json_value(
            raw, max_bytes=8192, max_depth=4, max_containers=8, max_structure_tokens=128
        )
        binding = ActionBinding.model_validate_json(raw, strict=True)
        if canonical_bytes(binding) != raw:
            raise PermissionError("owner_lockout_binding_noncanonical")
    run = OwnerLockoutRun.model_validate(
        {
            "reservation": parse_record(OwnerLockoutReservationV1, row["reservation_json"], 32768),
            "candidate": optional(OwnerLockoutCandidateV1, "candidate_json", 32768),
            "binding": binding,
            "factors": optional(OwnerLockoutFactorEvidenceV1, "factor_evidence_json", 16384),
            "replacement": optional(
                OwnerLockoutReplacementEvidenceV1, "replacement_evidence_json", 16384
            ),
            "state": row["state"],
            "revision": row["revision"],
            "updated_at": row["updated_at"],
            "closed_at": row["closed_at"],
            "close_reason": row["close_reason"],
        },
        strict=True,
    )
    expected = run_columns(run)
    for name, value in expected.items():
        observed = row[name]
        if type(observed) is not type(value) or observed != value:
            raise PermissionError("owner_lockout_run_projection_mismatch")
    _require_phase_links(run, authenticator)
    return run


def scope_from_authenticated_installation(
    intent: OwnershipIntent,
    *,
    enrollment_closure_id: str,
    household_id: str,
    owner_subject_id: str,
    owner_generation: int,
    profile_version: int,
    subject_authority_generation: int,
    execution_provenance: Literal["installed_intact", "offline_fixture"],
) -> OwnerLockoutScope:
    if type(intent) is not OwnershipIntent:
        raise TypeError("owner_lockout_exact_intent_required")
    source = canonical_mapping_bytes(
        {
            "install_record_id": intent.install_record_id,
            "approval_commitment_sha256": intent.approval_commitment_sha256,
            "source_policy_sha256": intent.source_policy_sha256,
            "consumed_claim_sha256": intent.consumed_claim_sha256,
            "preflight_report_sha256": intent.preflight_report_sha256,
            "candidate_manifest_sha256": intent.candidate_manifest_sha256,
        }
    )
    return OwnerLockoutScope(
        installation_epoch_id=intent.installation_epoch,
        installation_identity_commitment=hashlib.sha256(
            b"tuntun.owner-lockout.installation-identity.v1\x00" + intent.canonical()
        ).hexdigest(),
        database_genesis_id=intent.database_genesis_id,
        enrollment_closure_id=enrollment_closure_id,
        original_setup_request_id=None,
        qualified_source_identity_commitment=hashlib.sha256(
            b"tuntun.owner-lockout.source-identity.v1\x00" + source
        ).hexdigest(),
        execution_provenance=execution_provenance,
        household_id=household_id,
        owner_subject_id=owner_subject_id,
        owner_generation=owner_generation,
        profile_version=profile_version,
        subject_authority_generation=subject_authority_generation,
    )


def _require_projection(row: Mapping[str, object], values: Mapping[str, object]) -> None:
    if set(row) != set(values) | {"integrity_key_id", "integrity_hmac"}:
        raise PermissionError("owner_lockout_evidence_columns_invalid")
    for key, expected in values.items():
        actual = row[key]
        if type(actual) is not type(expected) or actual != expected:
            raise PermissionError("owner_lockout_evidence_projection_mismatch")


def parse_snapshot_columns(
    row: Mapping[str, object],
    run: OwnerLockoutRun,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> RetirementSnapshot:
    authenticator.require("auth.owner-lockout.retirement-snapshot.v1", row)
    snapshot = parse_record(RetirementSnapshot, row["members_json"], 1048576)
    _require_projection(
        row,
        {
            "run_id": snapshot.run_id,
            "members_json": snapshot.canonical(),
            "member_count": len(snapshot.members),
        },
    )
    intent = run.reservation.retirement_intent
    if (
        snapshot.run_id != str(run.run_id)
        or snapshot.scope != run.scope
        or snapshot.recovery_generation != run.reservation.recovery_generation_before
        or intent.snapshot_run_id != snapshot.run_id
        or intent.counts != RetirementCounts.from_members(snapshot.members)
        or intent.snapshot_commitment
        != authenticator.commitment(
            "auth.owner-lockout.retirement-snapshot.v1",
            snapshot.canonical(),
        )
    ):
        raise PermissionError("owner_lockout_snapshot_link_mismatch")
    require_retirement_capacity(snapshot)
    return snapshot


def parse_receipt_columns(
    row: Mapping[str, object],
    run: OwnerLockoutRun,
    snapshot: RetirementSnapshot,
    authenticator: OwnerLockoutRecordAuthenticator,
    *,
    allowed_run_owned_locators: frozenset[tuple[str, str]],
) -> RetirementReceipt:
    authenticator.require("auth.owner-lockout.retirement-receipt.v1", row)
    receipt = parse_record(RetirementReceipt, row["receipt_json"], 1048576)
    _require_projection(
        row,
        {
            "id": receipt.receipt_id,
            "run_id": receipt.run_id,
            "retired_at": receipt.retired_at,
            "receipt_json": receipt.canonical(),
        },
    )
    replacement, factors = run.replacement, run.factors
    if replacement is None or factors is None:
        raise PermissionError("owner_lockout_receipt_without_replacement")
    if (
        receipt.run_id != str(run.run_id)
        or receipt.receipt_id != replacement.retirement_receipt_id
        or receipt.retired_at != replacement.committed_at
        or receipt.recovery_generation_before != run.reservation.recovery_generation_before
        or receipt.recovery_generation_after != run.reservation.recovery_generation_after
        or receipt.snapshot_commitment != run.reservation.retirement_intent.snapshot_commitment
        or receipt.consumed_recovery_grant_id != factors.recovery_grant_id
        or receipt.consumed_recovery_challenge_id != run.reservation.registration_challenge_id
        or receipt.preserved_owner_state_commitment != snapshot.preserved_owner_state_commitment
        or replacement.retirement_receipt_commitment
        != authenticator.commitment(
            "auth.owner-lockout.retirement-receipt.v1",
            receipt.canonical(),
        )
    ):
        raise PermissionError("owner_lockout_receipt_link_mismatch")
    frozen = {(member.kind, member.locator): member for member in snapshot.members}
    before = {(member.kind, member.locator): member for member in receipt.before}
    if (
        len(allowed_run_owned_locators) != 6
        or frozen.keys() & allowed_run_owned_locators
        or before.keys() != frozen.keys() | allowed_run_owned_locators
    ):
        raise PermissionError("owner_lockout_receipt_membership_mismatch")
    for locator, member in frozen.items():
        if before[locator] != member:
            raise PermissionError("owner_lockout_receipt_prior_member_changed")
    for prior, after in zip(receipt.before, receipt.after, strict=True):
        if prior.immutable_projection_commitment != after.immutable_projection_commitment:
            raise PermissionError("owner_lockout_retirement_changed_immutable_authority")
        expected_version = prior.authority_version
        if prior.kind in {"webauthn_credentials", "admin_sessions"}:
            if expected_version is None or expected_version >= MAX_GENERATION:
                raise PermissionError("owner_lockout_authority_version_overflow")
            expected_version += 1
        if after.authority_version != expected_version:
            raise PermissionError("owner_lockout_retirement_version_mismatch")
        expected_state = {
            "webauthn_credentials": "retired",
            "auth_credentials": "retired",
            "admin_sessions": "retired",
            "loopback_session_proofs": "retired",
            "lan_admin_sessions": "retired",
            "webauthn_challenges": "consumed",
            "authentication_grants": "retired",
            "local_presence_receipts": "consumed",
            "authentication_challenges": "denied" if prior.lifecycle == "open" else prior.lifecycle,
            "prepared_mutations": prior.lifecycle,
            "action_proposals": prior.lifecycle,
        }[prior.kind]
        if after.lifecycle != expected_state:
            raise PermissionError("owner_lockout_retirement_lifecycle_mismatch")
    return receipt


def login_evidence_columns(evidence: OwnerLockoutLoginEvidenceV1) -> dict[str, object]:
    return {
        "admin_session_id": evidence.admin_session_id,
        "run_id": evidence.run_id,
        "login_challenge_id": evidence.login_challenge_id,
        "session_proof_key_sha256": bytes.fromhex(evidence.session_proof_key_sha256),
        "authenticated_at": evidence.authenticated_at,
        "evidence_json": evidence.canonical(),
    }


def parse_login_evidence_columns(
    row: Mapping[str, object],
    run: OwnerLockoutRun,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> OwnerLockoutLoginEvidenceV1:
    replacement = run.replacement
    if (
        run.state not in {"replacement_committed", "replacement_login_verified"}
        or replacement is None
    ):
        raise PermissionError("owner_lockout_login_evidence_state_mismatch")
    authenticator.require("auth.owner-lockout.login-evidence.v1", row)
    login = parse_record(OwnerLockoutLoginEvidenceV1, row["evidence_json"], 16384)
    _require_projection(row, login_evidence_columns(login))
    if (
        login.run_id != str(run.run_id)
        or login.replacement_credential_id != replacement.replacement_credential_id
        or login.replacement_credential_id_sha256 != replacement.replacement_credential_id_sha256
        or login.replacement_credential_version != replacement.replacement_credential_version
        or login.recovery_generation != replacement.recovery_generation_after
        or login.run_replacement_evidence_commitment
        != authenticator.commitment("auth.owner-lockout.replacement.v1", replacement.canonical())
        or login.authenticated_at < replacement.committed_at
    ):
        raise PermissionError("owner_lockout_login_evidence_link_mismatch")
    return login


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


def parse_qualification_columns(
    row: Mapping[str, object],
    login_row: Mapping[str, object],
    run: OwnerLockoutRun,
    authenticator: OwnerLockoutRecordAuthenticator,
) -> OwnerLockoutQualificationV1:
    if run.state != "replacement_login_verified" or run.replacement is None or run.factors is None:
        raise PermissionError("owner_lockout_qualification_state_mismatch")
    authenticator.require("auth.owner-lockout.qualification.v1", row)
    qualification = parse_record(OwnerLockoutQualificationV1, row["receipt_json"], 32768)
    _require_projection(row, qualification_columns(qualification))
    actual_scope = OwnerLockoutScope.model_validate(
        {key: getattr(qualification, key) for key in OwnerLockoutScope.model_fields}, strict=True
    )
    replacement = run.replacement
    if (
        actual_scope != run.scope
        or qualification.run_id != str(run.run_id)
        or qualification.recovery_generation != replacement.recovery_generation_after
        or qualification.replacement_credential_id != replacement.replacement_credential_id
        or qualification.replacement_credential_id_sha256
        != replacement.replacement_credential_id_sha256
        or qualification.replacement_public_key_sha256 != replacement.replacement_public_key_sha256
        or qualification.recovery_proof_key_sha256 != run.reservation.browser_proof_key_sha256
        or qualification.rp_id != run.reservation.rp_id
        or qualification.origin != run.reservation.origin
        or qualification.binding_commitment != replacement.binding_commitment
        or qualification.retirement_receipt_id != replacement.retirement_receipt_id
        or qualification.retirement_receipt_commitment != replacement.retirement_receipt_commitment
        or qualification.factor_evidence_commitment
        != authenticator.commitment("auth.owner-lockout.factors.v1", run.factors.canonical())
        or qualification.replacement_evidence_commitment
        != authenticator.commitment("auth.owner-lockout.replacement.v1", replacement.canonical())
        or qualification.qualified_at != run.updated_at
        or qualification.qualified_at < replacement.committed_at
    ):
        raise PermissionError("owner_lockout_qualification_link_mismatch")
    login = parse_login_evidence_columns(login_row, run, authenticator)
    if (
        login.run_id != qualification.run_id
        or login.admin_session_id != qualification.login_admin_session_id
        or login.login_challenge_id != qualification.login_challenge_id
        or login.replacement_credential_id != qualification.replacement_credential_id
        or login.replacement_credential_id_sha256 != qualification.replacement_credential_id_sha256
        or login.replacement_credential_version != qualification.replacement_credential_version
        or login.recovery_generation != qualification.recovery_generation
        or login.session_proof_key_sha256 != qualification.login_proof_key_sha256
        or login.run_replacement_evidence_commitment
        != qualification.replacement_evidence_commitment
        or not replacement.committed_at <= login.authenticated_at <= qualification.qualified_at
    ):
        raise PermissionError("owner_lockout_login_evidence_link_mismatch")
    return qualification
