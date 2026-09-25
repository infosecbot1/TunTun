"""Pure authenticated metadata; these envelopes confer no mutation authority."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import unicodedata
from dataclasses import dataclass, fields
from datetime import datetime, timedelta
from enum import Enum
from typing import Any, Literal, cast
from uuid import UUID

from pydantic import BaseModel
from tuntun_contracts.actions import ValidatedActionProposal
from tuntun_contracts.base import canonical_mapping_bytes
from tuntun_contracts.memory import MemoryProposalDraft
from tuntun_contracts.policy import AssuranceLevel, RiskTier
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.actions.assurance import proposal_assurance
from tuntun_core.services.identity.runtime import PrivateCommitmentService
from tuntun_core.services.policy.action_registry import ActionRule
from tuntun_core.services.storage_time import parse_utc_storage, utc_storage

type ApprovalKind = Literal[
    "memory", "identity_enrollment", "sensitive_change", "budget", "provider"
]
type ApprovalRisk = Literal["low", "medium", "high", "critical", "unavailable"]
type ApprovalSensitivityBand = Literal["low", "moderate", "high", "restricted", "unavailable"]
type ApprovalStorageImpact = Literal["none", "low", "moderate", "high", "unavailable"]


def _require(ok: bool) -> None:
    if not ok:
        raise ValueError("invalid approval evidence")


def _text(value: object, maximum: int) -> None:
    _require(type(value) is str)
    value = cast(str, value)
    _require(
        0 < len(value) <= maximum
        and value == unicodedata.normalize("NFC", value)
        and not any(unicodedata.category(c).startswith("C") for c in value)
    )


def _literal(value: object, choices: tuple[str, ...]) -> None:
    _require(type(value) is str and value in choices)


def _integer(value: object, minimum: int = 0) -> None:
    _require(type(value) is int and minimum <= value <= 2**53 - 1)


def _time(value: object) -> None:
    _require(type(value) is datetime)
    value = cast(datetime, value)
    _require(value.tzinfo is not None and value.utcoffset() == timedelta(0))
    _require(len(utc_storage(value)) == 27)


def _exact(value: object, cls: type[Any]) -> None:
    _require(type(value) is cls)
    if type(value) is ApprovalRequestKey or type(value) is CommitmentValue:
        value.__post_init__()


@dataclass(frozen=True, slots=True)
class CommitmentValue:
    algorithm: Literal["HMAC-SHA-256"]
    key_id: str
    value_b64: str

    def __post_init__(self) -> None:
        _literal(self.algorithm, ("HMAC-SHA-256",))
        _require(
            type(self.key_id) is str
            and re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9_.:-]{7,127}", self.key_id) is not None
        )
        _require(type(self.value_b64) is str and len(self.value_b64) == 44)
        try:
            raw = base64.b64decode(self.value_b64, validate=True)
            _require(len(raw) == 32 and base64.b64encode(raw).decode("ascii") == self.value_b64)
        except (ValueError, UnicodeError):
            raise ValueError("invalid approval evidence") from None


@dataclass(frozen=True, slots=True)
class ApprovalRequestKey:
    namespace: Literal["action", "memory"]
    request_id: UUID
    version: int

    def __post_init__(self) -> None:
        _literal(self.namespace, ("action", "memory"))
        _exact(self.request_id, UUID)
        _integer(self.version, 1)
        _require(self.version == 1)


@dataclass(frozen=True, slots=True)
class ApprovalRequestEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    actor_subject_id: UUID | None
    actor_authority_generation: int | None
    target_subject_id: UUID | None
    resource_type: str
    resource_id: UUID | None
    resource_scope: str | None
    session_id: UUID
    turn_id: UUID
    idempotency_key: UUID
    origin: Literal["admin", "local", "provider"] | None
    created_at: datetime
    expires_at: datetime
    action: str
    kind: ApprovalKind
    required_assurance: AssuranceLevel | None
    parameter_commitment: CommitmentValue | None
    policy_version: str | None
    policy_digest: str | None
    risk: ApprovalRisk
    sensitivity: ApprovalSensitivityBand
    storage_impact: ApprovalStorageImpact
    direct_target_count: int | None
    memory_request: ApprovalRequestKey | None
    memory_link_kind: Literal["reference", "intended_stage"] | None
    memory_draft_commitment: CommitmentValue | None
    memory_target_version: int | None
    memory_source_sensitivity: (
        Literal["public", "household", "personal", "sensitive", "restricted"] | None
    )

    def __post_init__(self) -> None:
        _exact(self.key, ApprovalRequestKey)
        for value in (self.household_id, self.session_id, self.turn_id, self.idempotency_key):
            _exact(value, UUID)
        for optional_id in (self.actor_subject_id, self.target_subject_id, self.resource_id):
            if optional_id is not None:
                _exact(optional_id, UUID)
        _text(self.resource_type, 64)
        _require(re.fullmatch(r"[a-z][a-z0-9_]{0,63}", self.resource_type) is not None)
        _text(self.action, 128)
        if self.resource_scope is not None:
            _text(self.resource_scope, 256)
        for stamp in (self.created_at, self.expires_at):
            _time(stamp)
        _require(self.created_at < self.expires_at)
        _literal(
            self.kind, ("memory", "identity_enrollment", "sensitive_change", "budget", "provider")
        )
        _literal(self.risk, ("low", "medium", "high", "critical", "unavailable"))
        _literal(self.sensitivity, ("low", "moderate", "high", "restricted", "unavailable"))
        _literal(self.storage_impact, ("none", "low", "moderate", "high", "unavailable"))
        if self.direct_target_count is not None:
            _integer(self.direct_target_count)
        for commitment in (self.parameter_commitment, self.memory_draft_commitment):
            if commitment is not None:
                _exact(commitment, CommitmentValue)
        if self.memory_request is not None:
            _exact(self.memory_request, ApprovalRequestKey)
        if self.key.namespace == "memory":
            bands = {
                "public": "low",
                "household": "moderate",
                "personal": "moderate",
                "sensitive": "high",
                "restricted": "restricted",
            }
            _literal(self.memory_source_sensitivity, tuple(bands))
            _require(self.sensitivity == bands[cast(str, self.memory_source_sensitivity)])
            if self.action == "memory.create":
                _require(self.memory_target_version is None)
            else:
                _integer(self.memory_target_version, 1)
            _require(
                self.actor_subject_id is not None
                and self.actor_subject_id == self.target_subject_id
                and self.actor_authority_generation is None
                and self.resource_type == "memory"
                and self.resource_scope is None
                and self.origin is None
                and self.required_assurance is None
                and self.parameter_commitment is None
                and self.policy_version is None
                and self.policy_digest is None
                and self.kind == "memory"
                and self.action in ("memory.create", "memory.replace", "memory.delete")
                and (self.resource_id is None) == (self.action == "memory.create")
                and self.risk == "unavailable"
                and self.storage_impact == "unavailable"
                and self.sensitivity != "unavailable"
                and self.direct_target_count == 1
                and self.memory_request is None
                and self.memory_link_kind is None
                and self.memory_draft_commitment is not None
            )
            return
        _require(self.memory_target_version is None and self.memory_source_sensitivity is None)
        if self.actor_subject_id is None:
            _require(self.actor_authority_generation is None)
        else:
            _require(
                type(self.actor_authority_generation) is int
                and self.actor_authority_generation >= 1
            )
        _literal(self.origin, ("admin", "local", "provider"))
        _exact(self.required_assurance, AssuranceLevel)
        _exact(self.parameter_commitment, CommitmentValue)
        _text(self.policy_version, 128)
        _require(
            type(self.policy_digest) is str
            and re.fullmatch(r"[0-9a-f]{64}", self.policy_digest) is not None
        )
        _require(self.risk != "unavailable")
        reference = self.action in (
            "memory.approve",
            "memory.edit_approve",
            "memory.reject",
            "memory.expire",
        )
        intention = self.action == "memory.propose"
        if reference or intention:
            _require(self.memory_request is not None)
            assert self.memory_request is not None
            _require(
                self.memory_request.namespace == "memory"
                and self.resource_id == self.memory_request.request_id
                and self.target_subject_id is not None
                and self.resource_type == "memory"
                and self.kind == "memory"
            )
            _literal(self.memory_link_kind, ("reference",) if reference else ("intended_stage",))
            _require((self.memory_draft_commitment is None) == reference)
        else:
            _require(
                self.memory_request is None
                and self.memory_link_kind is None
                and self.memory_draft_commitment is None
            )


@dataclass(frozen=True, slots=True)
class ApprovalDecisionEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    request_commitment: CommitmentValue
    decision: Literal["approved", "rejected"]
    cause: Literal["accepted_action", "memory_decision", "direct_memory_decision"]
    actor_subject_id: UUID | None
    reviewed_at: datetime
    grant_consumed_at: datetime
    grant_id: UUID
    decision_action_id: UUID | None
    claim_id: UUID | None
    receipt_id: UUID | None
    enrollment_id: UUID | None

    def __post_init__(self) -> None:
        _event(self.key, self.household_id, self.request_commitment, self.actor_subject_id)
        _literal(self.decision, ("approved", "rejected"))
        _literal(self.cause, ("accepted_action", "memory_decision", "direct_memory_decision"))
        _require((self.cause == "accepted_action") == (self.key.namespace == "action"))
        _time(self.reviewed_at)
        _time(self.grant_consumed_at)
        _require(self.grant_consumed_at <= self.reviewed_at)
        if self.cause == "accepted_action":
            _require(self.grant_consumed_at == self.reviewed_at)
        _exact(self.grant_id, UUID)
        for optional_id in (
            self.decision_action_id,
            self.claim_id,
            self.receipt_id,
            self.enrollment_id,
        ):
            if optional_id is not None:
                _exact(optional_id, UUID)
        if self.cause == "accepted_action":
            _require(
                self.decision == "approved"
                and self.decision_action_id == self.key.request_id
                and ((self.claim_id is None) != (self.receipt_id is None))
            )
        elif self.cause == "memory_decision":
            _require(
                self.actor_subject_id is not None
                and self.decision_action_id is not None
                and self.decision_action_id != self.key.request_id
                and self.claim_id is None
                and self.receipt_id is None
                and self.enrollment_id is None
            )
        else:
            _require(
                self.actor_subject_id is not None
                and self.decision_action_id is None
                and self.claim_id is None
                and self.receipt_id is None
                and self.enrollment_id is None
            )


@dataclass(frozen=True, slots=True)
class ApprovalClosureEvidence:
    key: ApprovalRequestKey
    household_id: UUID
    request_commitment: CommitmentValue
    cause: Literal["subject_revoked", "consent_revoked", "profile_deleted"]
    actor_subject_id: UUID | None
    closed_at: datetime

    def __post_init__(self) -> None:
        _event(self.key, self.household_id, self.request_commitment, self.actor_subject_id)
        _literal(self.cause, ("subject_revoked", "consent_revoked", "profile_deleted"))
        _time(self.closed_at)


def _event(
    key: ApprovalRequestKey, household: UUID, commitment: CommitmentValue, actor: UUID | None
) -> None:
    _exact(key, ApprovalRequestKey)
    _exact(household, UUID)
    _exact(commitment, CommitmentValue)
    if actor is not None:
        _exact(actor, UUID)


@dataclass(frozen=True, slots=True)
class SealedApprovalEvidence:
    payload: bytes
    commitment: CommitmentValue

    def __post_init__(self) -> None:
        _require(type(self.payload) is bytes and 0 < len(self.payload) <= 8192)
        _exact(self.commitment, CommitmentValue)


def approval_rule_digest(rule: ActionRule) -> str:
    _exact(rule, ActionRule)
    _text(rule.action_name, 128)
    _text(rule.version, 128)
    _exact(rule.risk, RiskTier)
    _exact(rule.assurance, AssuranceLevel)
    _require(type(rule.allowed_profile_classes) is frozenset)
    for profile in rule.allowed_profile_classes:
        _exact(profile, ProfileClass)
    _literal(rule.mode, ("mutation", "preemptive", "read_only"))
    _literal(rule.schema_version, ("1.0",))
    _integer(rule.maximum_uncertainty_micros)
    return hashlib.sha256(
        canonical_mapping_bytes(
            dict(
                action_name=rule.action_name,
                risk=rule.risk.value,
                assurance=rule.assurance.value,
                version=rule.version,
                allowed_profile_classes=sorted(p.value for p in rule.allowed_profile_classes),
                mode=rule.mode,
                schema_version=rule.schema_version,
                maximum_uncertainty_micros=rule.maximum_uncertainty_micros,
            )
        )
    ).hexdigest()


@dataclass(frozen=True, slots=True)
class ValidatedApprovalFacts:
    validated: ValidatedActionProposal
    rule: ActionRule
    policy_digest: str

    def __post_init__(self) -> None:
        _exact(self.validated, ValidatedActionProposal)
        try:
            rebuilt = ValidatedActionProposal.model_validate(
                self.validated.model_dump(mode="python")
            )
            _same_model_values(rebuilt, self.validated)
        except Exception:
            raise ValueError("invalid approval evidence") from None
        _require(
            type(self.policy_digest) is str
            and self.policy_digest == approval_rule_digest(self.rule)
        )
        _require(
            self.validated.binding.action_name == self.rule.action_name
            and self.validated.draft.action_name == self.rule.action_name
            and self.validated.draft.schema_version == self.rule.schema_version
            and self.validated.binding.policy_version == self.rule.version
            and self.validated.required_assurance
            == proposal_assurance(self.rule, self.validated.draft).value
        )


def _same_model_values(rebuilt: Any, original: Any) -> None:
    """Reject normalization/coercion, including inside model_copy-created trees."""
    _require(type(rebuilt) is type(original) and rebuilt == original)
    if isinstance(rebuilt, BaseModel):
        for name in type(rebuilt).model_fields:
            _same_model_values(getattr(rebuilt, name), getattr(original, name))
    elif type(rebuilt) in (tuple, list):
        for left, right in zip(rebuilt, original, strict=True):
            _same_model_values(left, right)
    elif type(rebuilt) is dict:
        for key in rebuilt:
            _same_model_values(rebuilt[key], original[key])


type _Record = ApprovalRequestEvidence | ApprovalDecisionEvidence | ApprovalClosureEvidence
_RECORDS = {
    "request": ApprovalRequestEvidence,
    "decision": ApprovalDecisionEvidence,
    "closure": ApprovalClosureEvidence,
}


def _encode(value: Any) -> Any:
    if value is None or type(value) in (str, int):
        return value
    if type(value) is UUID:
        return str(value)
    if type(value) is datetime:
        return utc_storage(value)
    if isinstance(value, Enum):
        return value.value
    result: dict[str, Any] = {}
    for field in fields(value):
        item = getattr(value, field.name)
        if (
            type(value) is ApprovalRequestEvidence
            and field.name == "actor_authority_generation"
            and type(item) is int
            and item >= 2**53
        ):
            result[field.name] = str(item)
        else:
            result[field.name] = _encode(item)
    return result


def _pairs(pairs: list[tuple[str, Any]]) -> dict[str, Any]:
    result: dict[str, Any] = {}
    for key, value in pairs:
        _require(key not in result)
        result[key] = value
    return result


def _bad_number(value: str) -> Any:
    raise ValueError("invalid approval evidence")


def _decode(cls: type[Any], value: Any) -> Any:
    _require(type(value) is dict and set(value) == {f.name for f in fields(cls)})
    result: dict[str, Any] = {}
    for name, item in value.items():
        if item is not None:
            if (
                cls is ApprovalRequestEvidence
                and name == "actor_authority_generation"
                and type(item) is str
            ):
                _require(re.fullmatch(r"[1-9][0-9]*", item, flags=re.ASCII) is not None)
                item = int(item)
                _require(item >= 2**53)
            elif name in ("key", "memory_request"):
                item = _decode(ApprovalRequestKey, item)
            elif name in ("parameter_commitment", "request_commitment", "memory_draft_commitment"):
                item = _decode(CommitmentValue, item)
            elif name.endswith("_id") or name == "idempotency_key":
                if name != "key_id":
                    _require(type(item) is str)
                    parsed = UUID(item)
                    _require(str(parsed) == item)
                    item = parsed
            elif name in (
                "created_at",
                "expires_at",
                "reviewed_at",
                "grant_consumed_at",
                "closed_at",
            ):
                item = parse_utc_storage(item)
            elif name == "required_assurance":
                _require(type(item) is str)
                item = AssuranceLevel(item)
        result[name] = item
    return cls(**result)


class ApprovalEvidenceCommitments:
    def __init__(self, commitments: PrivateCommitmentService) -> None:
        _exact(commitments, PrivateCommitmentService)
        self._commitments = commitments

    def _commit(self, purpose: str, payload: bytes) -> CommitmentValue:
        value = self._commitments.commit_private(purpose, payload)
        return CommitmentValue(value.algorithm, value.key_id, value.value_b64)

    def _seal(self, kind: str, value: _Record) -> SealedApprovalEvidence:
        _exact(value, _RECORDS[kind])
        value.__post_init__()
        payload = canonical_mapping_bytes(
            dict(
                format=1, key_id=self._commitments.key_id, record_kind=kind, payload=_encode(value)
            )
        )
        _require(len(payload) <= 8192)
        return SealedApprovalEvidence(
            payload, self._commit(f"owner.approval.{kind}.evidence.v1", payload)
        )

    def _open(self, kind: str, value: SealedApprovalEvidence) -> Any:
        try:
            _exact(value, SealedApprovalEvidence)
            value.__post_init__()
            expected = self._commit(f"owner.approval.{kind}.evidence.v1", value.payload)
            _require(
                value.commitment.algorithm == expected.algorithm
                and value.commitment.key_id == expected.key_id
                and hmac.compare_digest(value.commitment.value_b64, expected.value_b64)
            )
            document = json.loads(
                value.payload,
                object_pairs_hook=_pairs,
                parse_float=_bad_number,
                parse_constant=_bad_number,
            )
            _require(
                type(document) is dict
                and set(document) == {"format", "key_id", "record_kind", "payload"}
            )
            _require(
                type(document["format"]) is int
                and document["format"] == 1
                and document["key_id"] == expected.key_id
                and document["record_kind"] == kind
            )
            result = _decode(_RECORDS[kind], document["payload"])
            _require(self._seal(kind, result).payload == value.payload)
            return result
        except Exception:
            raise ValueError("invalid approval evidence") from None

    def seal_request(self, value: ApprovalRequestEvidence) -> SealedApprovalEvidence:
        return self._seal("request", value)

    def seal_decision(self, value: ApprovalDecisionEvidence) -> SealedApprovalEvidence:
        return self._seal("decision", value)

    def seal_closure(self, value: ApprovalClosureEvidence) -> SealedApprovalEvidence:
        return self._seal("closure", value)

    def open_request(self, value: SealedApprovalEvidence) -> ApprovalRequestEvidence:
        return cast(ApprovalRequestEvidence, self._open("request", value))

    def open_decision(self, value: SealedApprovalEvidence) -> ApprovalDecisionEvidence:
        return cast(ApprovalDecisionEvidence, self._open("decision", value))

    def open_closure(self, value: SealedApprovalEvidence) -> ApprovalClosureEvidence:
        return cast(ApprovalClosureEvidence, self._open("closure", value))

    def commit_memory_draft(self, draft: MemoryProposalDraft) -> CommitmentValue:
        try:
            _exact(draft, MemoryProposalDraft)
            rebuilt = MemoryProposalDraft.model_validate(draft.model_dump(mode="python"))
            _same_model_values(rebuilt, draft)
            payload = canonical_mapping_bytes(
                dict(format=1, proposal_version=1, draft=draft.model_dump(mode="json"))
            )
            return self._commit("owner.approval.memory-draft.identity.v1", payload)
        except Exception:
            raise ValueError("invalid approval evidence") from None
