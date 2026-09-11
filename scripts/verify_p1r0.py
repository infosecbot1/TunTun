"""Verify a signed P1R0 owner decision against exact release evidence."""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from hashlib import sha256
from typing import Any, Protocol
from uuid import NAMESPACE_URL, UUID, uuid5

from tuntun_contracts.actions import ActionBinding, ReleaseP1R0ActionDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext

from scripts.evidence import SignedEvidence, SignerRegistry, canonical, open_signed_evidence

_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_COMMIT = re.compile(r"^[0-9a-f]{40,64}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_POLICY_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_EVIDENCE_KEYS = frozenset(
    {
        "acceptance_report_sha256",
        "security_evidence_sha256",
        "soak_evidence_sha256",
        "family_trial_sha256",
    }
)
_AUTH_WINDOW = timedelta(minutes=5)


class P1R0PasskeyReceiptVerifier(Protocol):
    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment: ...

    async def verify(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext: ...


@dataclass(frozen=True, slots=True)
class P1R0BindingContext:
    household_id: UUID
    policy_version: str
    owner_session_id: UUID
    owner_subject_id: UUID

    def __post_init__(self) -> None:
        if (
            type(self.household_id) is not UUID
            or self.household_id.int == 0
            or type(self.owner_session_id) is not UUID
            or self.owner_session_id.int == 0
            or type(self.owner_subject_id) is not UUID
            or self.owner_subject_id.int == 0
            or type(self.policy_version) is not str
            or _POLICY_VERSION.fullmatch(self.policy_version) is None
        ):
            raise ValueError("P1R0 binding context rejected")


@dataclass(frozen=True, slots=True)
class P1R0Decision:
    allowed: bool
    failures: tuple[str, ...]
    candidate_version: str | None = None
    candidate_commit: str | None = None
    evidence_hashes: dict[str, str] | None = None


def build_p1r0_binding(
    version: str,
    commit: str,
    evidence_hashes: Mapping[str, str],
    context: P1R0BindingContext,
    commitment_service: P1R0PasskeyReceiptVerifier,
    *,
    expires_at: datetime,
) -> ActionBinding:
    checked_hashes = _evidence_hashes(evidence_hashes)
    if (
        type(version) is not str
        or _VERSION.fullmatch(version) is None
        or type(commit) is not str
        or _COMMIT.fullmatch(commit) is None
        or type(context) is not P1R0BindingContext
        or not _aware(expires_at)
    ):
        raise ValueError("P1R0 binding input rejected")
    release_key = {
        "candidate_version": version,
        "candidate_commit": commit,
        "decision": "approve",
        "evidence_hashes": checked_hashes,
        "expires_at": _canonical_timestamp(expires_at),
    }
    release_key_hash = sha256(canonical(release_key)).hexdigest()
    evidence_commitment = commitment_service.commitment(
        "release.p1r0.evidence",
        checked_hashes,
    )
    if type(evidence_commitment) is not Commitment:
        raise ValueError("P1R0 commitment rejected")
    action_parameters = {
        "candidate_commit": commit,
        "candidate_version": version,
        "evidence_commitment": evidence_commitment.model_dump(mode="json"),
        "expires_at": _canonical_timestamp(expires_at),
    }
    parameters_commitment = commitment_service.commitment("release.p1r0", action_parameters)
    if type(parameters_commitment) is not Commitment:
        raise ValueError("P1R0 commitment rejected")

    def stable(kind: str) -> UUID:
        return uuid5(NAMESPACE_URL, f"tuntun:release:p1r0:{kind}:{release_key_hash}")

    draft = ReleaseP1R0ActionDraft(
        proposal_id=stable("proposal"),
        schema_version="1.0",
        resource_type="release_candidate",
        resource_id=stable("resource"),
        parameters_commitment=parameters_commitment,
        uncertainty_micros=0,
        expires_at=expires_at.astimezone(UTC),
        idempotency_key=stable("idempotency"),
        action_name="release.p1r0",
        candidate_version=version,
        candidate_commit=commit,
        evidence_commitment=evidence_commitment,
    )
    return ActionBinding(
        household_id=context.household_id,
        proposal_id=draft.proposal_id,
        turn_id=stable("turn"),
        idempotency_key=draft.idempotency_key,
        action_name=draft.action_name,
        resource_type=draft.resource_type,
        resource_id=draft.resource_id,
        parameter_commitment=draft.parameters_commitment,
        policy_version=context.policy_version,
        session_id=context.owner_session_id,
        subject_id=context.owner_subject_id,
    )


async def verify_p1r0(
    envelope: SignedEvidence | Mapping[str, Any] | object,
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    evidence_hashes: Mapping[str, str],
    version: str,
    commit: str,
    now: datetime,
    receipt_verifier: P1R0PasskeyReceiptVerifier,
    binding_context: P1R0BindingContext,
) -> P1R0Decision:
    try:
        checked_hashes = _evidence_hashes(evidence_hashes)
    except (TypeError, ValueError):
        return P1R0Decision(False, ("evidence_hashes",))
    if (
        type(version) is not str
        or _VERSION.fullmatch(version) is None
        or type(commit) is not str
        or _COMMIT.fullmatch(commit) is None
        or type(binding_context) is not P1R0BindingContext
        or not isinstance(registry, SignerRegistry)
        or not _aware(now)
    ):
        return P1R0Decision(False, ("approval_context",))
    try:
        checked_envelope = _signed(envelope)
        record = registry.records.get(checked_envelope.protected.key_id)
        if record is None or record.key_role != "owner":
            raise ValueError("P1R0 signer role rejected")
        approval = open_signed_evidence(
            checked_envelope,
            schema,
            registry,
            "p1r0_approval",
            now,
        )
    except (TypeError, ValueError):
        return P1R0Decision(False, ("approval_envelope",))

    expected: dict[str, object] = {
        "schema_version": "tuntun.p1r0-approval.v1",
        "decision": "approve",
        "candidate_version": version,
        "candidate_commit": commit,
        **checked_hashes,
    }
    failures = [name for name, value in expected.items() if approval.get(name) != value]
    try:
        approved_at = _timestamp(approval.get("approved_at"))
        expires_at = _timestamp(approval.get("expires_at"))
    except (TypeError, ValueError):
        failures.append("approval_time")
        approved_at = now.astimezone(UTC)
        expires_at = approved_at
    else:
        if not (
            approved_at < expires_at
            and approved_at <= checked_envelope.protected.signed_at <= approved_at + _AUTH_WINDOW
            and checked_envelope.protected.signed_at < expires_at
            and checked_envelope.protected.signed_at <= now
        ):
            failures.append("approval_time")

    if failures:
        return P1R0Decision(False, tuple(dict.fromkeys(failures)))

    expected_binding: ActionBinding | None = None
    try:
        expected_binding = build_p1r0_binding(
            version,
            commit,
            checked_hashes,
            binding_context,
            receipt_verifier,
            expires_at=expires_at,
        )
        raw_binding = approval.get("auth_binding")
        if not isinstance(raw_binding, Mapping):
            raise ValueError
        supplied_binding = ActionBinding.model_validate_json(canonical(raw_binding), strict=True)
        if supplied_binding != expected_binding or dict(raw_binding) != expected_binding.model_dump(
            mode="json"
        ):
            raise ValueError
    except (AttributeError, TypeError, ValueError, RuntimeError):
        failures.append("auth_binding")

    if failures:
        return P1R0Decision(False, tuple(dict.fromkeys(failures)))
    assert expected_binding is not None
    try:
        receipt_id = UUID(_exact_string(approval.get("auth_receipt_id")))
        context = await receipt_verifier.verify(receipt_id, expected_binding, approved_at)
    except (AttributeError, TypeError, ValueError, PermissionError, RuntimeError):
        return P1R0Decision(False, ("passkey_receipt",))
    if (
        type(context) is not AuthContext
        or context.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or context.assurance_source != "passkey"
        or context.grant_id is None
        or context.subject_id != binding_context.owner_subject_id
        or context.binding != expected_binding
        or context.consumed_at != approved_at
    ):
        return P1R0Decision(False, ("passkey_receipt",))
    return P1R0Decision(True, (), version, commit, dict(checked_hashes))


def _evidence_hashes(values: Mapping[str, str]) -> dict[str, str]:
    if not isinstance(values, Mapping) or set(values) != _EVIDENCE_KEYS:
        raise ValueError("P1R0 evidence hashes rejected")
    result: dict[str, str] = {}
    for name in sorted(_EVIDENCE_KEYS):
        value = values[name]
        if type(value) is not str or _DIGEST.fullmatch(value) is None:
            raise ValueError("P1R0 evidence hashes rejected")
        result[name] = value
    return result


def _signed(value: SignedEvidence | Mapping[str, Any] | object) -> SignedEvidence:
    if isinstance(value, SignedEvidence):
        return SignedEvidence.model_validate(value.model_dump(mode="python"), strict=True)
    if not isinstance(value, Mapping):
        raise ValueError("P1R0 envelope rejected")
    return SignedEvidence.model_validate_json(canonical(value), strict=True)


def _timestamp(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("P1R0 timestamp rejected")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("P1R0 timestamp rejected") from None
    if not _aware(parsed):
        raise ValueError("P1R0 timestamp rejected")
    return parsed.astimezone(UTC)


def _aware(value: object) -> bool:
    return (
        isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None
    )


def _canonical_timestamp(value: datetime) -> str:
    if not _aware(value):
        raise ValueError("P1R0 timestamp rejected")
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _exact_string(value: object) -> str:
    if type(value) is not str or not value:
        raise ValueError("P1R0 string rejected")
    return value


__all__ = [
    "P1R0BindingContext",
    "P1R0Decision",
    "P1R0PasskeyReceiptVerifier",
    "build_p1r0_binding",
    "verify_p1r0",
]
