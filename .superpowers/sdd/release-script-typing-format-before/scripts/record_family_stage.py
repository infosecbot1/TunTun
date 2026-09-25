"""Verify the ordered, signed Phase 1 family-private-beta trial."""

from __future__ import annotations

import argparse
import re
import sys
from collections.abc import Mapping
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from typing import Any, Literal, Protocol, cast
from uuid import NAMESPACE_URL, UUID, uuid5

if __package__ in {None, ""}:
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    sys.modules.setdefault("scripts.record_family_stage", sys.modules[__name__])

import jsonschema  # type: ignore[import-untyped]
from pydantic import ValidationError
from tuntun_contracts.actions import ActionBinding, FamilyStageReviewActionDraft
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import AssuranceLevel, AuthContext

from scripts.evidence import (
    EvidenceSigningService,
    SignedEvidence,
    SignerRegistry,
    canonical,
    open_signed_evidence,
    parse_control_json,
    read_stable_bytes,
    signed_envelope_sha256,
    write_new_private_file,
)

_VERSION = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._+-]{0,127}$")
_COMMIT = re.compile(r"^[0-9a-f]{40,64}$")
_DIGEST = re.compile(r"^[0-9a-f]{64}$")
_ADULT_STAGE_SECONDS = 48 * 60 * 60
_CHILD_STAGE_SECONDS = 60 * 60
_MAX_STAGE_SECONDS = 14 * 24 * 60 * 60
_MAX_CLOCK_SKEW_SECONDS = 5 * 60
_MAX_SCHEMA_BYTES = 512 * 1024
_OBSERVATION_FIELDS = frozenset(
    {
        "schema_version",
        "stage_kind",
        "candidate_version",
        "candidate_commit",
        "started_at",
        "ended_at",
        "monotonic_started_ns",
        "monotonic_ended_ns",
        "sample_chain_sha256",
        "installed_artifact_sha256",
        "severity_0_count",
        "severity_1_count",
        "privacy_failure_count",
        "stop_failure_count",
        "cross_profile_leak_count",
        "unapproved_memory_write_count",
        "unsafe_action_count",
        "private_data_finding_count",
        "writes_queued_at_start",
        "interaction_gated_identity_only",
        "unknown_candidate_storage_absent",
        "prior_review_sha256",
        "children",
    }
)
_ZERO_METRICS = (
    "severity_0_count",
    "severity_1_count",
    "privacy_failure_count",
    "stop_failure_count",
    "cross_profile_leak_count",
    "unapproved_memory_write_count",
    "unsafe_action_count",
    "private_data_finding_count",
)
_SAFE_START_FIELDS = (
    "writes_queued_at_start",
    "interaction_gated_identity_only",
    "unknown_candidate_storage_absent",
)

FamilyStageKind = Literal["owner", "second_adult", "child_trial"]


@dataclass(frozen=True, slots=True)
class FamilyChildConsent:
    child_subject_id: UUID
    guardian_subject_id: UUID
    guardian_consent_receipt_id: UUID


@dataclass(frozen=True, slots=True)
class FamilyStageObservation:
    stage_kind: FamilyStageKind
    candidate_version: str
    candidate_commit: str
    started_at: datetime
    ended_at: datetime
    monotonic_started_ns: int
    monotonic_ended_ns: int
    sample_chain_sha256: str
    installed_artifact_sha256: str
    severity_0_count: int = 0
    severity_1_count: int = 0
    privacy_failure_count: int = 0
    stop_failure_count: int = 0
    cross_profile_leak_count: int = 0
    unapproved_memory_write_count: int = 0
    unsafe_action_count: int = 0
    private_data_finding_count: int = 0
    writes_queued_at_start: bool = True
    interaction_gated_identity_only: bool = True
    unknown_candidate_storage_absent: bool = True
    prior_review_sha256: str | None = None
    children: tuple[FamilyChildConsent, ...] = ()


class TrustedFamilyStageObservationCollector(Protocol):
    def collect(
        self,
        stage_kind: FamilyStageKind,
        version: str,
        commit: str,
    ) -> FamilyStageObservation: ...


class InstalledFamilyStageState(Protocol):
    def artifact_sha256(self, version: str, commit: str) -> str: ...


class FamilyReviewReceiptVerifier(Protocol):
    """Reopen a consumed owner passkey receipt for one exact stage review."""

    def commitment(self, purpose: str, parameters: dict[str, Any]) -> Commitment: ...

    def verify_owner(
        self,
        receipt_id: UUID,
        expected_binding: ActionBinding,
        approved_at: datetime,
    ) -> AuthContext: ...


class FamilyConsentReceiptVerifier(Protocol):
    """Reopen a current guardian consent receipt for a child trial."""

    def verify(
        self,
        receipt_id: UUID,
        child_subject_id: UUID,
        guardian_subject_id: UUID,
        purpose: str,
        at: datetime,
    ) -> None: ...


@dataclass(frozen=True, slots=True)
class TrialDecision:
    allowed: bool
    failures: tuple[str, ...]


@dataclass(frozen=True, slots=True)
class VerifiedFamilyStage:
    stage_kind: Literal["owner", "second_adult"]
    candidate_version: str
    candidate_commit: str
    envelope_sha256: str
    installed_artifact_sha256: str
    started_at: datetime
    ended_at: datetime


@dataclass(frozen=True, slots=True)
class _OpenedStage:
    envelope: SignedEvidence
    payload: Mapping[str, Any]
    started_at: datetime
    ended_at: datetime
    envelope_sha256: str


@dataclass(frozen=True, slots=True)
class _OpenedReview:
    envelope: SignedEvidence
    payload: Mapping[str, Any]
    approved_at: datetime
    expires_at: datetime
    envelope_sha256: str


@dataclass(frozen=True, slots=True)
class _ChildConsent:
    receipt_id: UUID
    child_subject_id: UUID
    guardian_subject_id: UUID


def family_stage_resource_id(stage_sha256: str) -> UUID:
    if type(stage_sha256) is not str or _DIGEST.fullmatch(stage_sha256) is None:
        raise ValueError("family stage digest rejected")
    return uuid5(NAMESPACE_URL, f"tuntun:family-stage:{stage_sha256}")


def reconstruct_review_binding(
    review: Mapping[str, Any],
    expected_stage_sha256: str,
    receipt_verifier: FamilyReviewReceiptVerifier,
) -> ActionBinding:
    if (
        not isinstance(review, Mapping)
        or review.get("reviewed_stage_sha256") != expected_stage_sha256
    ):
        raise ValueError("family review stage binding rejected")
    raw_binding = review.get("auth_binding")
    if not isinstance(raw_binding, Mapping):
        raise ValueError("family review action binding rejected")
    approved_at = _timestamp(review.get("approved_at"))
    expires_at = _timestamp(review.get("expires_at"))
    decision_value = _exact_string(review.get("decision"))
    if decision_value not in {"proceed", "stop"}:
        raise ValueError("family review decision rejected")
    decision = cast(Literal["proceed", "stop"], decision_value)
    parameters: dict[str, Any] = {
        "candidate_version": _exact_string(review.get("candidate_version")),
        "candidate_commit": _exact_string(review.get("candidate_commit")),
        "reviewed_stage_sha256": expected_stage_sha256,
        "decision": decision,
        "expires_at": _canonical_timestamp(expires_at),
    }
    commitment = receipt_verifier.commitment("release.family_stage.review", parameters)
    if type(commitment) is not Commitment:
        raise ValueError("family review commitment rejected")
    try:
        supplied = ActionBinding.model_validate_json(canonical(raw_binding), strict=True)
        draft = FamilyStageReviewActionDraft(
            proposal_id=supplied.proposal_id,
            schema_version="1.0",
            resource_type="family_stage",
            resource_id=family_stage_resource_id(expected_stage_sha256),
            parameters_commitment=commitment,
            uncertainty_micros=0,
            expires_at=expires_at,
            idempotency_key=supplied.idempotency_key,
            action_name="release.family_stage.review",
            candidate_version=parameters["candidate_version"],
            candidate_commit=parameters["candidate_commit"],
            reviewed_stage_sha256=expected_stage_sha256,
            decision=decision,
        )
        expected = ActionBinding(
            household_id=supplied.household_id,
            proposal_id=draft.proposal_id,
            turn_id=supplied.turn_id,
            idempotency_key=draft.idempotency_key,
            action_name=draft.action_name,
            resource_type=draft.resource_type,
            resource_id=draft.resource_id,
            parameter_commitment=draft.parameters_commitment,
            policy_version=supplied.policy_version,
            session_id=supplied.session_id,
            subject_id=supplied.subject_id,
        )
    except (TypeError, ValueError):
        raise ValueError("family review action binding rejected") from None
    if supplied != expected or dict(raw_binding) != expected.model_dump(mode="json"):
        raise ValueError("family review action binding rejected")
    if approved_at >= expires_at:
        raise ValueError("family review time rejected")
    return expected


def verify_review_authorization(
    review: _OpenedReview,
    expected_stage_sha256: str,
    now: datetime,
    receipt_verifier: FamilyReviewReceiptVerifier,
) -> ActionBinding:
    binding = reconstruct_review_binding(
        review.payload,
        expected_stage_sha256,
        receipt_verifier,
    )
    if not (review.approved_at <= review.envelope.protected.signed_at <= now < review.expires_at):
        raise PermissionError("family review time rejected")
    receipt_id = UUID(_exact_string(review.payload.get("auth_receipt_id")))
    context = receipt_verifier.verify_owner(receipt_id, binding, review.approved_at)
    if (
        type(context) is not AuthContext
        or context.assurance is not AssuranceLevel.PASSKEY_VERIFIED
        or context.assurance_source != "passkey"
        or context.grant_id is None
        or context.subject_id != binding.subject_id
        or context.binding != binding
        or context.consumed_at != review.approved_at
    ):
        raise PermissionError("family review owner receipt rejected")
    return binding


def verify_family_stage(
    envelope: SignedEvidence | Mapping[str, Any],
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
) -> VerifiedFamilyStage:
    if (
        type(version) is not str
        or _VERSION.fullmatch(version) is None
        or type(commit) is not str
        or _COMMIT.fullmatch(commit) is None
        or not isinstance(registry, SignerRegistry)
        or not _aware(now)
    ):
        raise ValueError("family stage review context rejected")
    checked_envelope = _signed(envelope)
    _require_signer_role(checked_envelope, registry, "automation")
    payload = open_signed_evidence(
        checked_envelope,
        schema,
        registry,
        "family_stage",
        now,
    )
    opened = _opened_stage(checked_envelope, payload)
    kind = payload.get("stage_kind")
    if kind not in {"owner", "second_adult"}:
        raise ValueError("adult family stage required for owner review")
    checked_kind = cast(Literal["owner", "second_adult"], kind)
    failures: list[str] = []
    _verify_stage(
        opened,
        expected_kind=checked_kind,
        minimum_seconds=_ADULT_STAGE_SECONDS,
        version=version,
        commit=commit,
        now=now,
        failures=failures,
    )
    if failures:
        raise ValueError("family stage rejected: " + ",".join(_deduplicate(failures)))
    installed_artifact = payload.get("installed_artifact_sha256")
    if type(installed_artifact) is not str:
        raise ValueError("family stage artifact rejected")
    return VerifiedFamilyStage(
        stage_kind=checked_kind,
        candidate_version=version,
        candidate_commit=commit,
        envelope_sha256=opened.envelope_sha256,
        installed_artifact_sha256=installed_artifact,
        started_at=opened.started_at,
        ended_at=opened.ended_at,
    )


def record_family_stage(
    stage_kind: FamilyStageKind,
    version: str,
    commit: str,
    collector: TrustedFamilyStageObservationCollector,
    installed_state: InstalledFamilyStageState,
    signer: EvidenceSigningService,
    schema: Mapping[str, Any],
    registry: SignerRegistry,
    now: datetime,
) -> SignedEvidence:
    """Create one stage envelope solely from a trusted elapsed observation source."""
    if (
        stage_kind not in {"owner", "second_adult", "child_trial"}
        or type(version) is not str
        or _VERSION.fullmatch(version) is None
        or type(commit) is not str
        or _COMMIT.fullmatch(commit) is None
        or not callable(getattr(collector, "collect", None))
        or not callable(getattr(installed_state, "artifact_sha256", None))
        or signer.purpose != "family_stage"
        or not isinstance(schema, Mapping)
        or type(registry) is not SignerRegistry
        or not _aware(now)
    ):
        raise ValueError("family stage recording context rejected")
    observation = collector.collect(stage_kind, version, commit)
    if type(observation) is not FamilyStageObservation:
        raise ValueError("family stage observation rejected")
    minimum_seconds = _CHILD_STAGE_SECONDS if stage_kind == "child_trial" else _ADULT_STAGE_SECONDS
    wall_started = observation.started_at
    wall_ended = observation.ended_at
    monotonic_started = observation.monotonic_started_ns
    monotonic_ended = observation.monotonic_ended_ns
    if (
        observation.stage_kind != stage_kind
        or observation.candidate_version != version
        or observation.candidate_commit != commit
        or not _aware(wall_started)
        or not _aware(wall_ended)
        or wall_started >= wall_ended
        or wall_ended > now
        or type(monotonic_started) is not int
        or type(monotonic_ended) is not int
        or monotonic_started < 0
        or monotonic_ended <= monotonic_started
    ):
        raise ValueError("family stage observation rejected")
    wall_seconds = int((wall_ended - wall_started).total_seconds())
    monotonic_seconds = (monotonic_ended - monotonic_started) // 1_000_000_000
    if (
        not minimum_seconds <= wall_seconds <= _MAX_STAGE_SECONDS
        or not minimum_seconds <= monotonic_seconds <= _MAX_STAGE_SECONDS
        or abs(wall_seconds - monotonic_seconds) > _MAX_CLOCK_SKEW_SECONDS
        or type(observation.sample_chain_sha256) is not str
        or _DIGEST.fullmatch(observation.sample_chain_sha256) is None
        or type(observation.installed_artifact_sha256) is not str
        or _DIGEST.fullmatch(observation.installed_artifact_sha256) is None
        or any(
            type(getattr(observation, name)) is not int or getattr(observation, name) != 0
            for name in _ZERO_METRICS
        )
        or any(getattr(observation, name) is not True for name in _SAFE_START_FIELDS)
    ):
        raise ValueError("family stage observation rejected")
    prior_review = observation.prior_review_sha256
    children = observation.children
    if (
        type(children) is not tuple
        or any(type(item) is not FamilyChildConsent for item in children)
        or (stage_kind == "owner" and (prior_review is not None or children))
        or (
            stage_kind == "second_adult"
            and (
                type(prior_review) is not str or _DIGEST.fullmatch(prior_review) is None or children
            )
        )
        or (
            stage_kind == "child_trial"
            and (
                type(prior_review) is not str
                or _DIGEST.fullmatch(prior_review) is None
                or not children
                or not _valid_child_consents(children)
            )
        )
    ):
        raise ValueError("family stage observation rejected")
    installed_artifact = installed_state.artifact_sha256(version, commit)
    if (
        type(installed_artifact) is not str
        or _DIGEST.fullmatch(installed_artifact) is None
        or installed_artifact != observation.installed_artifact_sha256
    ):
        raise ValueError("family stage installed artifact rejected")
    payload: dict[str, Any] = {
        "schema_version": "tuntun.family-stage.v1",
        "stage_kind": stage_kind,
        "candidate_version": version,
        "candidate_commit": commit,
        "started_at": _canonical_timestamp(wall_started),
        "ended_at": _canonical_timestamp(wall_ended),
        "monotonic_elapsed_seconds": monotonic_seconds,
        "sample_chain_sha256": observation.sample_chain_sha256,
        "installed_artifact_sha256": installed_artifact,
        **{name: getattr(observation, name) for name in _ZERO_METRICS},
        **{name: getattr(observation, name) for name in _SAFE_START_FIELDS},
    }
    if prior_review is not None:
        payload["prior_review_sha256"] = prior_review
    if children:
        payload["children"] = [
            {
                "child_subject_id": str(item.child_subject_id),
                "guardian_subject_id": str(item.guardian_subject_id),
                "guardian_consent_receipt_id": str(item.guardian_consent_receipt_id),
            }
            for item in children
        ]
    signed = signer.sign(payload)
    if type(signed) is not SignedEvidence:
        raise PermissionError("family stage signer rejected")
    if stage_kind != "child_trial":
        verify_family_stage(signed, schema, registry, version, commit, now)
        return signed
    _require_signer_role(signed, registry, "automation")
    opened_payload = open_signed_evidence(signed, schema, registry, "family_stage", now)
    opened = _opened_stage(signed, opened_payload)
    failures: list[str] = []
    _verify_stage(
        opened,
        expected_kind="child_trial",
        minimum_seconds=_CHILD_STAGE_SECONDS,
        version=version,
        commit=commit,
        now=now,
        failures=failures,
    )
    _parse_children(opened, failures)
    if failures:
        raise ValueError("family stage rejected: " + ",".join(_deduplicate(failures)))
    return signed


def _valid_child_consents(children: tuple[FamilyChildConsent, ...]) -> bool:
    if len(children) > 16:
        return False
    child_ids: set[UUID] = set()
    receipt_ids: set[UUID] = set()
    for item in children:
        if (
            type(item.child_subject_id) is not UUID
            or type(item.guardian_subject_id) is not UUID
            or type(item.guardian_consent_receipt_id) is not UUID
            or item.child_subject_id.int == 0
            or item.guardian_subject_id.int == 0
            or item.guardian_consent_receipt_id.int == 0
            or item.child_subject_id == item.guardian_subject_id
            or item.child_subject_id in child_ids
            or item.guardian_consent_receipt_id in receipt_ids
        ):
            return False
        child_ids.add(item.child_subject_id)
        receipt_ids.add(item.guardian_consent_receipt_id)
    return True


def verify_trial(
    envelope: SignedEvidence | Mapping[str, Any],
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    review_receipt_verifier: FamilyReviewReceiptVerifier,
    consent_receipt_verifier: FamilyConsentReceiptVerifier,
) -> TrialDecision:
    if (
        type(version) is not str
        or _VERSION.fullmatch(version) is None
        or type(commit) is not str
        or _COMMIT.fullmatch(commit) is None
        or not isinstance(registry, SignerRegistry)
        or not _aware(now)
    ):
        return TrialDecision(False, ("trial_context",))
    try:
        trial_envelope = _signed(envelope)
        _require_signer_role(trial_envelope, registry, "automation")
        report = open_signed_evidence(
            trial_envelope,
            schemas["family_trial"],
            registry,
            "family_trial",
            now,
        )
    except (KeyError, TypeError, ValueError):
        return TrialDecision(False, ("trial_envelope",))

    return _verify_trial_payload(
        report,
        trial_signed_at=trial_envelope.protected.signed_at,
        schemas=schemas,
        registry=registry,
        version=version,
        commit=commit,
        now=now,
        review_receipt_verifier=review_receipt_verifier,
        consent_receipt_verifier=consent_receipt_verifier,
    )


def _verify_trial_payload(
    report: Mapping[str, Any],
    *,
    trial_signed_at: datetime,
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    review_receipt_verifier: FamilyReviewReceiptVerifier,
    consent_receipt_verifier: FamilyConsentReceiptVerifier,
) -> TrialDecision:
    failures: list[str] = []
    pending_reviews: list[tuple[_OpenedReview, _OpenedStage, str]] = []
    pending_consents: tuple[_ChildConsent, ...] = ()

    if report.get("candidate_version") != version:
        failures.append("candidate_version")
    if report.get("candidate_commit") != commit:
        failures.append("candidate_commit")

    stages = _open_stages(report.get("stages"), schemas, registry, now, failures)
    reviews = _open_reviews(report.get("reviews"), schemas, registry, now, failures)
    if len(stages) == 2:
        if tuple(stage.payload.get("stage_kind") for stage in stages) != (
            "owner",
            "second_adult",
        ):
            failures.append("stage_order")
        _verify_stage(
            stages[0],
            expected_kind="owner",
            minimum_seconds=_ADULT_STAGE_SECONDS,
            version=version,
            commit=commit,
            now=now,
            failures=failures,
        )
        _verify_stage(
            stages[1],
            expected_kind="second_adult",
            minimum_seconds=_ADULT_STAGE_SECONDS,
            version=version,
            commit=commit,
            now=now,
            failures=failures,
        )
        if stages[1].started_at < stages[0].ended_at:
            failures.append("stage_overlap")
        if stages[0].payload.get("installed_artifact_sha256") != stages[1].payload.get(
            "installed_artifact_sha256"
        ):
            failures.append("installed_artifact_drift")
    elif not any(item.startswith("stage:") for item in failures):
        failures.append("stage_count")

    children_enrolled = report.get("children_enrolled") is True
    expected_review_count = 2 if children_enrolled else 1
    if len(reviews) != expected_review_count and not any(
        item.startswith("review:") for item in failures
    ):
        failures.append("review_count")

    if len(stages) == 2 and reviews:
        _verify_review_locally(
            reviews[0],
            stages[0],
            label="owner_review",
            version=version,
            commit=commit,
            now=now,
            failures=failures,
        )
        pending_reviews.append((reviews[0], stages[0], "owner_review"))
        if stages[1].payload.get("prior_review_sha256") != reviews[0].envelope_sha256:
            failures.append("second_adult_stage:prior_review")
        if not (
            stages[0].ended_at
            <= reviews[0].approved_at
            <= reviews[0].envelope.protected.signed_at
            <= stages[1].started_at
            < reviews[0].expires_at
        ):
            failures.append("second_adult_stage:order")

    child = _open_child_stage(report, schemas, registry, now, failures)
    if children_enrolled:
        if child is None:
            if "child_stage:invalid" not in failures:
                failures.append("child_stage:invalid")
        else:
            _verify_stage(
                child,
                expected_kind="child_trial",
                minimum_seconds=_CHILD_STAGE_SECONDS,
                version=version,
                commit=commit,
                now=now,
                failures=failures,
            )
            if len(stages) == 2 and (
                child.payload.get("installed_artifact_sha256")
                != stages[0].payload.get("installed_artifact_sha256")
            ):
                failures.append("installed_artifact_drift")
            if len(stages) != 2 or len(reviews) != 2:
                failures.append("child_stage:prior_review")
            else:
                _verify_review_locally(
                    reviews[1],
                    stages[1],
                    label="child_stage:review",
                    version=version,
                    commit=commit,
                    now=now,
                    failures=failures,
                )
                pending_reviews.append((reviews[1], stages[1], "child_stage:review"))
                if child.payload.get("prior_review_sha256") != reviews[1].envelope_sha256:
                    failures.append("child_stage:prior_review")
                if not (
                    stages[1].ended_at
                    <= reviews[1].approved_at
                    <= reviews[1].envelope.protected.signed_at
                    <= child.started_at
                    < reviews[1].expires_at
                ):
                    failures.append("child_stage:order")
            pending_consents = _parse_children(child, failures)
    elif child is not None:
        failures.append("unexpected_child_stage")

    all_envelopes = [stage.envelope_sha256 for stage in stages]
    all_envelopes.extend(review.envelope_sha256 for review in reviews)
    if child is not None:
        all_envelopes.append(child.envelope_sha256)
    if len(all_envelopes) != len(set(all_envelopes)):
        failures.append("duplicate_evidence")
    inner_signed_at = [stage.envelope.protected.signed_at for stage in stages]
    inner_signed_at.extend(review.envelope.protected.signed_at for review in reviews)
    if child is not None:
        inner_signed_at.append(child.envelope.protected.signed_at)
    if inner_signed_at and trial_signed_at < max(inner_signed_at):
        failures.append("trial_order")

    if not failures:
        for review, stage, label in pending_reviews:
            try:
                verify_review_authorization(
                    review,
                    stage.envelope_sha256,
                    now,
                    review_receipt_verifier,
                )
            except (TypeError, ValueError, PermissionError, RuntimeError):
                failures.append(f"{label}:auth_receipt")
                break
    if not failures:
        _verify_consent_receipts(
            pending_consents,
            child,
            consent_receipt_verifier,
            failures,
        )
    return TrialDecision(not failures, _deduplicate(failures))


def assemble_family_trial(
    stages: tuple[SignedEvidence, SignedEvidence],
    reviews: tuple[SignedEvidence, ...],
    child_stage: SignedEvidence | None,
    *,
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    version: str,
    commit: str,
    now: datetime,
    review_receipt_verifier: FamilyReviewReceiptVerifier,
    consent_receipt_verifier: FamilyConsentReceiptVerifier,
    signer: EvidenceSigningService,
) -> SignedEvidence:
    """Sign an aggregate only after every supplied component and receipt passes."""
    if (
        type(stages) is not tuple
        or len(stages) != 2
        or any(type(item) is not SignedEvidence for item in stages)
        or type(reviews) is not tuple
        or any(type(item) is not SignedEvidence for item in reviews)
        or (child_stage is not None and type(child_stage) is not SignedEvidence)
        or signer.purpose != "family_trial"
        or not _aware(now)
    ):
        raise ValueError("family trial assembly context rejected")
    payload: dict[str, Any] = {
        "schema_version": "tuntun.family-trial.v1",
        "candidate_version": version,
        "candidate_commit": commit,
        "children_enrolled": child_stage is not None,
        "stages": [item.model_dump(mode="json") for item in stages],
        "reviews": [item.model_dump(mode="json") for item in reviews],
    }
    if child_stage is not None:
        payload["child_stage"] = child_stage.model_dump(mode="json")
    try:
        schema = schemas["family_trial"]
        jsonschema.Draft202012Validator.check_schema(schema)
        jsonschema.Draft202012Validator(
            schema,
            format_checker=jsonschema.FormatChecker(),
        ).validate(payload)
    except (KeyError, TypeError, ValueError, jsonschema.SchemaError, jsonschema.ValidationError):
        raise ValueError("family trial assembly schema rejected") from None
    preflight = _verify_trial_payload(
        payload,
        trial_signed_at=now,
        schemas=schemas,
        registry=registry,
        version=version,
        commit=commit,
        now=now,
        review_receipt_verifier=review_receipt_verifier,
        consent_receipt_verifier=consent_receipt_verifier,
    )
    if not preflight.allowed:
        raise ValueError("family trial verification failed: " + ",".join(preflight.failures))
    signed = signer.sign(payload)
    if type(signed) is not SignedEvidence:
        raise PermissionError("family trial signer rejected")
    final = verify_trial(
        signed,
        schemas,
        registry,
        version,
        commit,
        now,
        review_receipt_verifier,
        consent_receipt_verifier,
    )
    if not final.allowed:
        raise PermissionError("family trial signed envelope rejected: " + ",".join(final.failures))
    return signed


def _open_stages(
    raw_stages: object,
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    now: datetime,
    failures: list[str],
) -> tuple[_OpenedStage, ...]:
    if type(raw_stages) not in {tuple, list}:
        failures.append("stage_count")
        return ()
    stage_rows = cast(list[object] | tuple[object, ...], raw_stages)
    stages: list[_OpenedStage] = []
    for index, raw in enumerate(stage_rows):
        try:
            envelope = _signed(raw)
            _require_signer_role(envelope, registry, "automation")
            payload = open_signed_evidence(
                envelope,
                schemas["family_stage"],
                registry,
                "family_stage",
                now,
            )
            stages.append(_opened_stage(envelope, payload))
        except (KeyError, TypeError, ValueError):
            failures.append(f"stage:{index}:invalid")
    return tuple(stages)


def _open_reviews(
    raw_reviews: object,
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    now: datetime,
    failures: list[str],
) -> tuple[_OpenedReview, ...]:
    if type(raw_reviews) not in {tuple, list}:
        failures.append("review_count")
        return ()
    review_rows = cast(list[object] | tuple[object, ...], raw_reviews)
    reviews: list[_OpenedReview] = []
    for index, raw in enumerate(review_rows):
        try:
            envelope = _signed(raw)
            _require_signer_role(envelope, registry, "owner")
            payload = open_signed_evidence(
                envelope,
                schemas["family_review"],
                registry,
                "family_review",
                now,
            )
            reviews.append(_opened_review(envelope, payload))
        except (KeyError, TypeError, ValueError):
            failures.append(f"review:{index}:invalid")
    return tuple(reviews)


def _open_child_stage(
    report: Mapping[str, Any],
    schemas: Mapping[str, Mapping[str, Any]],
    registry: SignerRegistry,
    now: datetime,
    failures: list[str],
) -> _OpenedStage | None:
    raw = report.get("child_stage")
    if raw is None:
        return None
    try:
        envelope = _signed(raw)
        _require_signer_role(envelope, registry, "automation")
        payload = open_signed_evidence(
            envelope,
            schemas["family_stage"],
            registry,
            "family_stage",
            now,
        )
        return _opened_stage(envelope, payload)
    except (KeyError, TypeError, ValueError):
        failures.append("child_stage:invalid")
        return None


def _opened_stage(envelope: SignedEvidence, payload: Mapping[str, Any]) -> _OpenedStage:
    return _OpenedStage(
        envelope=envelope,
        payload=payload,
        started_at=_timestamp(payload.get("started_at")),
        ended_at=_timestamp(payload.get("ended_at")),
        envelope_sha256=signed_envelope_sha256(envelope),
    )


def _opened_review(envelope: SignedEvidence, payload: Mapping[str, Any]) -> _OpenedReview:
    return _OpenedReview(
        envelope=envelope,
        payload=payload,
        approved_at=_timestamp(payload.get("approved_at")),
        expires_at=_timestamp(payload.get("expires_at")),
        envelope_sha256=signed_envelope_sha256(envelope),
    )


def _verify_stage(
    stage: _OpenedStage,
    *,
    expected_kind: str,
    minimum_seconds: int,
    version: str,
    commit: str,
    now: datetime,
    failures: list[str],
) -> None:
    prefix = "child_stage" if expected_kind == "child_trial" else f"{expected_kind}_stage"
    payload = stage.payload
    if payload.get("stage_kind") != expected_kind:
        failures.append(f"{prefix}:kind")
    if payload.get("candidate_version") != version or payload.get("candidate_commit") != commit:
        failures.append(f"{prefix}:candidate")
    wall_seconds = int((stage.ended_at - stage.started_at).total_seconds())
    elapsed = payload.get("monotonic_elapsed_seconds")
    if (
        type(elapsed) is not int
        or not minimum_seconds <= elapsed <= _MAX_STAGE_SECONDS
        or not minimum_seconds <= wall_seconds <= _MAX_STAGE_SECONDS
        or abs(wall_seconds - elapsed) > _MAX_CLOCK_SKEW_SECONDS
        or stage.ended_at > stage.envelope.protected.signed_at
        or stage.envelope.protected.signed_at > now
    ):
        failures.append(f"{prefix}:elapsed")
    if any(type(payload.get(name)) is not int or payload.get(name) != 0 for name in _ZERO_METRICS):
        category = (
            "severity"
            if payload.get("severity_0_count") != 0 or payload.get("severity_1_count") != 0
            else "privacy_or_safety"
        )
        failures.append(f"{prefix}:{category}")
    if any(payload.get(name) is not True for name in _SAFE_START_FIELDS):
        failures.append(f"{prefix}:safe_start")
    for name in ("sample_chain_sha256", "installed_artifact_sha256"):
        value = payload.get(name)
        if type(value) is not str or _DIGEST.fullmatch(value) is None:
            failures.append(f"{prefix}:provenance")
            break


def _verify_review_locally(
    review: _OpenedReview,
    stage: _OpenedStage,
    *,
    label: str,
    version: str,
    commit: str,
    now: datetime,
    failures: list[str],
) -> None:
    if review.payload.get("reviewed_stage_sha256") != stage.envelope_sha256:
        failures.append(f"{label}:stage_binding")
    if (
        review.payload.get("candidate_version") != version
        or review.payload.get("candidate_commit") != commit
        or review.payload.get("decision") != "proceed"
    ):
        failures.append(f"{label}:decision")
    if not (review.approved_at <= review.envelope.protected.signed_at <= now < review.expires_at):
        failures.append(f"{label}:auth_receipt")


def _parse_children(
    child: _OpenedStage,
    failures: list[str],
) -> tuple[_ChildConsent, ...]:
    raw_children = child.payload.get("children")
    if type(raw_children) not in {tuple, list} or not raw_children:
        failures.append("child_stage:guardian_consent")
        return ()
    identities: set[UUID] = set()
    parsed: list[_ChildConsent] = []
    for raw in raw_children:
        try:
            if not isinstance(raw, Mapping):
                raise ValueError
            child_id = UUID(_exact_string(raw.get("child_subject_id")))
            guardian_id = UUID(_exact_string(raw.get("guardian_subject_id")))
            receipt_id = UUID(_exact_string(raw.get("guardian_consent_receipt_id")))
            if child_id in identities or child_id == guardian_id:
                raise ValueError
            identities.add(child_id)
            parsed.append(
                _ChildConsent(
                    receipt_id=receipt_id,
                    child_subject_id=child_id,
                    guardian_subject_id=guardian_id,
                )
            )
        except (TypeError, ValueError):
            failures.append("child_stage:guardian_consent")
    return tuple(parsed)


def _verify_consent_receipts(
    consents: tuple[_ChildConsent, ...],
    child: _OpenedStage | None,
    verifier: FamilyConsentReceiptVerifier,
    failures: list[str],
) -> None:
    if not consents:
        return
    if child is None:
        failures.append("child_stage:guardian_consent")
        return
    for consent in consents:
        try:
            verifier.verify(
                consent.receipt_id,
                consent.child_subject_id,
                consent.guardian_subject_id,
                "private_beta_child_trial",
                child.started_at,
            )
        except (TypeError, ValueError, PermissionError, RuntimeError):
            failures.append("child_stage:guardian_consent")


def _signed(value: SignedEvidence | Mapping[str, Any] | object) -> SignedEvidence:
    if isinstance(value, SignedEvidence):
        return SignedEvidence.model_validate(value.model_dump(mode="python"), strict=True)
    if not isinstance(value, Mapping):
        raise ValueError("signed evidence rejected")
    return SignedEvidence.model_validate_json(canonical(value), strict=True)


def _require_signer_role(
    envelope: SignedEvidence,
    registry: SignerRegistry,
    expected: str,
) -> None:
    record = registry.records.get(envelope.protected.key_id)
    if record is None or record.key_role != expected:
        raise ValueError("evidence signer role rejected")


def _timestamp(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("evidence timestamp rejected")
    try:
        parsed = datetime.fromisoformat(value)
    except ValueError:
        raise ValueError("evidence timestamp rejected") from None
    if not _aware(parsed):
        raise ValueError("evidence timestamp rejected")
    return parsed.astimezone(UTC)


def _canonical_timestamp(value: datetime) -> str:
    return value.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _aware(value: object) -> bool:
    return (
        isinstance(value, datetime) and value.tzinfo is not None and value.utcoffset() is not None
    )


def _exact_string(value: object) -> str:
    if type(value) is not str or not value:
        raise ValueError("evidence string rejected")
    return value


def _deduplicate(values: list[str]) -> tuple[str, ...]:
    return tuple(dict.fromkeys(values))


class _FixedUtcClock:
    def __init__(self, value: datetime) -> None:
        self._value = value

    def now(self) -> datetime:
        return self._value


class _ConfiguredFamilyStageCollector:
    def __init__(self, path: Path) -> None:
        self._path = path

    def collect(
        self,
        stage_kind: FamilyStageKind,
        version: str,
        commit: str,
    ) -> FamilyStageObservation:
        raw = parse_control_json(self._path, max_bytes=256 * 1024, require_canonical=True)
        if (
            not isinstance(raw, Mapping)
            or set(raw) - _OBSERVATION_FIELDS
            or raw.get("schema_version") != "tuntun.family-stage-observation.v1"
            or raw.get("stage_kind") != stage_kind
            or raw.get("candidate_version") != version
            or raw.get("candidate_commit") != commit
        ):
            raise PermissionError("trusted family-stage measurement adapter rejected observation")
        children = _children_from_observation(raw.get("children", ()))
        return FamilyStageObservation(
            stage_kind=stage_kind,
            candidate_version=version,
            candidate_commit=commit,
            started_at=_timestamp(raw.get("started_at")),
            ended_at=_timestamp(raw.get("ended_at")),
            monotonic_started_ns=_exact_int(raw.get("monotonic_started_ns")),
            monotonic_ended_ns=_exact_int(raw.get("monotonic_ended_ns")),
            sample_chain_sha256=_exact_string(raw.get("sample_chain_sha256")),
            installed_artifact_sha256=_exact_string(raw.get("installed_artifact_sha256")),
            severity_0_count=_exact_int(raw.get("severity_0_count")),
            severity_1_count=_exact_int(raw.get("severity_1_count")),
            privacy_failure_count=_exact_int(raw.get("privacy_failure_count")),
            stop_failure_count=_exact_int(raw.get("stop_failure_count")),
            cross_profile_leak_count=_exact_int(raw.get("cross_profile_leak_count")),
            unapproved_memory_write_count=_exact_int(
                raw.get("unapproved_memory_write_count")
            ),
            unsafe_action_count=_exact_int(raw.get("unsafe_action_count")),
            private_data_finding_count=_exact_int(raw.get("private_data_finding_count")),
            writes_queued_at_start=_exact_bool(raw.get("writes_queued_at_start")),
            interaction_gated_identity_only=_exact_bool(
                raw.get("interaction_gated_identity_only")
            ),
            unknown_candidate_storage_absent=_exact_bool(
                raw.get("unknown_candidate_storage_absent")
            ),
            prior_review_sha256=_optional_string(raw.get("prior_review_sha256")),
            children=children,
        )


class _ConfiguredInstalledFamilyState:
    def __init__(self, path: Path) -> None:
        self._path = path

    def artifact_sha256(self, version: str, commit: str) -> str:
        raw = parse_control_json(self._path, max_bytes=16 * 1024, require_canonical=True)
        if (
            not isinstance(raw, Mapping)
            or set(raw)
            != {
                "schema_version",
                "version",
                "commit",
                "installed_artifact_sha256",
            }
            or raw.get("schema_version") != "tuntun.release-installed-state.v1"
            or raw.get("version") != version
            or raw.get("commit") != commit
        ):
            raise PermissionError("trusted installed-state adapter rejected candidate")
        return _exact_string(raw.get("installed_artifact_sha256"))


def _children_from_observation(raw: object) -> tuple[FamilyChildConsent, ...]:
    if raw is None or raw == ():
        return ()
    if type(raw) is not list:
        raise PermissionError("trusted family-stage measurement adapter rejected observation")
    children: list[FamilyChildConsent] = []
    for item in raw:
        if not isinstance(item, Mapping) or set(item) != {
            "child_subject_id",
            "guardian_subject_id",
            "guardian_consent_receipt_id",
        }:
            raise PermissionError("trusted family-stage measurement adapter rejected observation")
        try:
            children.append(
                FamilyChildConsent(
                    child_subject_id=UUID(_exact_string(item.get("child_subject_id"))),
                    guardian_subject_id=UUID(_exact_string(item.get("guardian_subject_id"))),
                    guardian_consent_receipt_id=UUID(
                        _exact_string(item.get("guardian_consent_receipt_id"))
                    ),
                )
            )
        except ValueError:
            raise PermissionError(
                "trusted family-stage measurement adapter rejected observation"
            ) from None
    return tuple(children)


def _load_schema(path: Path) -> dict[str, Any]:
    raw = parse_control_json(path, max_bytes=_MAX_SCHEMA_BYTES, require_canonical=False)
    if type(raw) is not dict:
        raise ValueError("family evidence schema root must be an object")
    jsonschema.Draft202012Validator.check_schema(raw)
    return raw


def _load_signed(path: Path) -> SignedEvidence:
    try:
        return SignedEvidence.model_validate_json(
            read_stable_bytes(path, max_bytes=2_097_152),
            strict=True,
        )
    except ValidationError as error:
        raise ValueError("family signed evidence file invalid") from error


def _validate_stage_dependencies(
    args: argparse.Namespace, observation: FamilyStageObservation
) -> None:
    expected_duration = (
        _CHILD_STAGE_SECONDS if args.stage_kind == "child_trial" else _ADULT_STAGE_SECONDS
    )
    if args.duration_seconds != expected_duration:
        raise ValueError("family stage duration argument rejected")
    if args.stage_kind == "owner":
        if args.prior_review is not None or args.guardian_consents is not None:
            raise ValueError("owner stage dependency arguments rejected")
        return
    if args.prior_review is None:
        raise ValueError("prior family review is required")
    prior = _load_signed(args.prior_review)
    if observation.prior_review_sha256 != signed_envelope_sha256(prior):
        raise ValueError("prior family review binding rejected")
    if args.stage_kind == "second_adult":
        if args.guardian_consents is not None:
            raise ValueError("second-adult guardian consent argument rejected")
        return
    if args.guardian_consents is None:
        raise ValueError("child guardian consent export is required")
    exported = parse_control_json(
        args.guardian_consents,
        max_bytes=64 * 1024,
        require_canonical=True,
    )
    expected = [
        {
            "child_subject_id": str(item.child_subject_id),
            "guardian_subject_id": str(item.guardian_subject_id),
            "guardian_consent_receipt_id": str(item.guardian_consent_receipt_id),
        }
        for item in observation.children
    ]
    if (
        not isinstance(exported, Mapping)
        or set(exported)
        != {
            "schema_version",
            "purpose",
            "candidate_version",
            "candidate_commit",
            "children",
        }
        or exported.get("schema_version") != "tuntun.release-child-trial-consents.v1"
        or exported.get("purpose") != "private_beta_child_trial"
        or exported.get("candidate_version") != args.version
        or exported.get("candidate_commit") != args.commit
        or exported.get("children") != expected
    ):
        raise PermissionError("child guardian consent export rejected")


def _cmd_run(args: argparse.Namespace) -> int:
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    composition = load_release_ceremony_composition()
    try:
        ceremony_now = datetime.now(UTC)
        collector = _ConfiguredFamilyStageCollector(
            composition.family_observation_path(args.stage_kind)
        )
        observation = collector.collect(args.stage_kind, args.version, args.commit)
        _validate_stage_dependencies(args, observation)
        envelope = record_family_stage(
            args.stage_kind,
            args.version,
            args.commit,
            collector,
            _ConfiguredInstalledFamilyState(composition.installed_state_path()),
            composition.signer(args.signer_service, "family_stage", _FixedUtcClock(ceremony_now)),
            _load_schema(composition.evidence_schema_path("family_stage")),
            composition.signer_registry(),
            ceremony_now,
        )
        write_new_private_file(
            args.output,
            canonical(envelope.model_dump(mode="json")),
            max_bytes=2_097_152,
        )
        return 0
    finally:
        composition.close()


def _family_schemas_from_composition(composition: object) -> dict[str, dict[str, Any]]:
    path_for = getattr(composition, "evidence_schema_path", None)
    if not callable(path_for):
        raise PermissionError("release evidence schemas are not configured")
    return {
        role: _load_schema(path_for(role))
        for role in ("family_stage", "family_review", "family_trial")
    }


def _cmd_assemble(args: argparse.Namespace) -> int:
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    composition = load_release_ceremony_composition()
    try:
        if (args.child is None) == (args.children_not_enrolled is False):
            raise ValueError("exactly one child enrollment state is required")
        if args.child is None and args.adult_review is not None:
            raise ValueError("adult review is only accepted for a child trial")
        if args.child is not None and args.adult_review is None:
            raise ValueError("adult review is required for a child trial")
        now = datetime.now(UTC)
        review_verifier = composition.family_review_receipt_verifier(
            current_candidate=(args.version, args.commit)
        )
        consent_verifier = composition.family_consent_receipt_verifier()
        reviews: tuple[SignedEvidence, ...] = (_load_signed(args.owner_review),)
        if args.adult_review is not None:
            reviews += (_load_signed(args.adult_review),)
        envelope = assemble_family_trial(
            (_load_signed(args.owner), _load_signed(args.adult)),
            reviews,
            None if args.child is None else _load_signed(args.child),
            schemas=_family_schemas_from_composition(composition),
            registry=composition.signer_registry(),
            version=args.version,
            commit=args.commit,
            now=now,
            review_receipt_verifier=review_verifier,
            consent_receipt_verifier=consent_verifier,
            signer=composition.signer(
                args.signer_service,
                "family_trial",
                _FixedUtcClock(now),
            ),
        )
        write_new_private_file(
            args.output,
            canonical(envelope.model_dump(mode="json")),
            max_bytes=2_097_152,
        )
        return 0
    finally:
        composition.close()


def _cmd_verify(args: argparse.Namespace) -> int:
    from scripts.evidence_schema_paths import load_evidence_schema_paths
    from scripts.release_ceremony_composition import load_release_ceremony_composition

    composition = load_release_ceremony_composition()
    try:
        schema_paths = load_evidence_schema_paths(
            args.evidence_schema_paths,
            args.evidence_schema_paths_schema,
        )
        composition.require_release_schema_paths(schema_paths)
        composition.require_signer_registry_paths(
            args.signer_registry,
            args.signer_registry_schema,
        )
        schemas = {
            role: _load_schema(schema_paths[role])
            for role in ("family_stage", "family_review", "family_trial")
        }
        now = datetime.now(UTC)
        decision = verify_trial(
            _load_signed(args.trial),
            schemas,
            composition.signer_registry(),
            args.version,
            args.commit,
            now,
            composition.family_review_receipt_verifier(
                current_candidate=(args.version, args.commit)
            ),
            composition.family_consent_receipt_verifier(),
        )
        if not decision.allowed:
            raise PermissionError("family trial rejected: " + ",".join(decision.failures))
        print("family trial: PASS")
        return 0
    finally:
        composition.close()


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description="Phase 1 family-trial evidence tooling")
    commands = parser.add_subparsers(dest="command", required=True)
    run = commands.add_parser("run", help="record one trusted family trial stage")
    run.add_argument(
        "--stage-kind", choices=("owner", "second_adult", "child_trial"), required=True
    )
    run.add_argument("--duration-seconds", type=int, required=True)
    run.add_argument("--prior-review", type=Path)
    run.add_argument("--guardian-consents", type=Path)
    run.add_argument("--version", required=True)
    run.add_argument("--commit", required=True)
    run.add_argument("--signer-service", required=True)
    run.add_argument("--output", type=Path, required=True)
    run.set_defaults(func=_cmd_run)

    assemble = commands.add_parser("assemble", help="assemble one verified family trial")
    assemble.add_argument("--owner", type=Path, required=True)
    assemble.add_argument("--owner-review", type=Path, required=True)
    assemble.add_argument("--adult", type=Path, required=True)
    assemble.add_argument("--adult-review", type=Path)
    children = assemble.add_mutually_exclusive_group(required=True)
    children.add_argument("--child", type=Path)
    children.add_argument("--children-not-enrolled", action="store_true")
    assemble.add_argument("--version", required=True)
    assemble.add_argument("--commit", required=True)
    assemble.add_argument("--signer-service", required=True)
    assemble.add_argument("--output", type=Path, required=True)
    assemble.set_defaults(func=_cmd_assemble)

    verify = commands.add_parser("verify", help="verify one complete family trial")
    verify.add_argument("trial", type=Path)
    verify.add_argument("--evidence-schema-paths", type=Path, required=True)
    verify.add_argument("--evidence-schema-paths-schema", type=Path, required=True)
    verify.add_argument("--signer-registry", type=Path, required=True)
    verify.add_argument("--signer-registry-schema", type=Path, required=True)
    verify.add_argument("--version", required=True)
    verify.add_argument("--commit", required=True)
    verify.set_defaults(func=_cmd_verify)
    return parser


def main(argv: list[str] | None = None) -> int:
    args = _parser().parse_args(argv)
    try:
        return int(args.func(args))
    except (PermissionError, RuntimeError, TypeError, ValueError) as error:
        print(str(error), file=sys.stderr)
        return 2
    except OSError:
        print("family ceremony file unavailable", file=sys.stderr)
        return 2


def _exact_int(value: object) -> int:
    if type(value) is not int:
        raise ValueError("family observation integer rejected")
    return value


def _exact_bool(value: object) -> bool:
    if type(value) is not bool:
        raise ValueError("family observation boolean rejected")
    return value


def _optional_string(value: object) -> str | None:
    if value is None:
        return None
    return _exact_string(value)


if __name__ == "__main__":
    raise SystemExit(main())


__all__ = [
    "FamilyChildConsent",
    "FamilyConsentReceiptVerifier",
    "FamilyStageObservation",
    "FamilyReviewReceiptVerifier",
    "InstalledFamilyStageState",
    "TrustedFamilyStageObservationCollector",
    "TrialDecision",
    "VerifiedFamilyStage",
    "assemble_family_trial",
    "family_stage_resource_id",
    "record_family_stage",
    "reconstruct_review_binding",
    "verify_review_authorization",
    "verify_family_stage",
    "verify_trial",
]
