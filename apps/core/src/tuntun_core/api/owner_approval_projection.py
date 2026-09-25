"""Pure presentation of already verified approval history."""

import hmac
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import cast

from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    VerifiedApprovalHistory,
    VerifiedDecisionFacts,
)
from tuntun_core.api.owner_admin_dtos import ApprovalState
from tuntun_core.services.actions.approval_evidence import (
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
)

_REFERENCES = frozenset({"memory.approve", "memory.edit_approve", "memory.reject", "memory.expire"})
# Presentation vocabulary, not a current policy/assurance lookup. Keep the finite
# signed producer cohort explicit so unknown actions cannot receive success copy.
_SENSITIVE_ACTIONS = frozenset(
    {
        "timer.create",
        "timer.cancel",
        "profile.create",
        "profile.edit",
        "profile.revoke",
        "profile.delete",
        "profile.export",
        "consent.grant",
        "consent.revoke",
        "search.profile_mode.change",
        "search.experimental.activate",
        "privacy.off",
        "mute.off",
        "reachy.gesture_test",
        "offline.prompt_test",
        "access.change",
        "credential.passkey.add",
        "credential.passkey.revoke",
        "credential.pin.change",
        "credential.recovery.rotate",
        "audit.export",
        "audit.verify",
        "backup.create",
        "backup.verify",
        "backup.recovery_key.create",
        "backup.restore",
        "release.p1r0",
        "release.latency.accept",
        "release.family_stage.review",
        "security.finding.suppress",
    }
)
_ACTION_COPY = {
    "identity.enroll": ("identity_enrollment", "approval.identity.enroll"),
    "identity.enrollment.cancel": ("identity_enrollment", "approval.identity.cancel"),
    "budget.change": ("budget", "approval.budget.change"),
    "provider.review": ("provider", "approval.provider.review"),
    "provider.configure": ("provider", "approval.provider.configure"),
}


@dataclass(frozen=True, slots=True)
class ProjectedApprovalRequest:
    request: ApprovalRequestEvidence
    state: ApprovalState
    reviewed_at: datetime | None
    summary: str


def project_approval_requests(
    history: VerifiedApprovalHistory, *, now: datetime
) -> tuple[ProjectedApprovalRequest, ...]:
    """Validate the whole verified value before folding; never authenticate here."""
    _time(now)
    _require(type(history) is VerifiedApprovalHistory)
    _require(type(history.requests) is tuple and len(history.requests) <= 4096)
    _require(type(history.decisions) is tuple and len(history.decisions) <= 4096)
    requests: dict[ApprovalRequestKey, ApprovalRequestEvidence] = {}
    summaries: dict[ApprovalRequestKey, str] = {}
    for request in history.requests:
        _require(type(request) is ApprovalRequestEvidence)
        request.__post_init__()
        _require(request.created_at <= now and request.key not in requests)
        requests[request.key] = request
        summaries[request.key] = _summary(request)
    _require(len({request.household_id for request in requests.values()}) <= 1)
    facts: dict[ApprovalRequestKey, VerifiedDecisionFacts] = {}
    for fact in history.decisions:
        _require(type(fact) is VerifiedDecisionFacts and type(fact.key) is ApprovalRequestKey)
        fact.key.__post_init__()
        _require(fact.key in requests and fact.key not in facts)
        _fact(fact, requests[fact.key], now)
        facts[fact.key] = fact
    folded: set[ApprovalRequestKey] = set()
    for request in requests.values():
        if request.action not in _REFERENCES | {"memory.propose"}:
            continue
        _require(request.memory_request is not None)
        underlying = requests.get(cast(ApprovalRequestKey, request.memory_request))
        if underlying is None:
            _require(request.action == "memory.propose")
            continue
        _require(
            underlying.key.namespace == "memory"
            and request.household_id == underlying.household_id
            and request.resource_id == underlying.key.request_id
            and request.target_subject_id == underlying.target_subject_id
        )
        if request.action == "memory.propose":
            assert request.memory_draft_commitment is not None
            assert underlying.memory_draft_commitment is not None
            _require(
                _same_commitment(
                    request.memory_draft_commitment,
                    underlying.memory_draft_commitment,
                )
            )
        folded.add(request.key)
    result: list[ProjectedApprovalRequest] = []
    for request in sorted(
        requests.values(),
        key=lambda item: (
            item.created_at,
            item.key.namespace,
            item.key.request_id.bytes,
            item.key.version,
        ),
    ):
        if request.key in folded:
            continue
        selected_fact = facts.get(request.key)
        summary = summaries[request.key]
        reviewed_at = None
        state: ApprovalState
        if selected_fact is not None and selected_fact.decision in {"approved", "rejected"}:
            state = cast(ApprovalState, selected_fact.decision)
            reviewed_at = selected_fact.reviewed_at
        elif (
            selected_fact is not None
            and selected_fact.closed_at is not None
            and selected_fact.closed_at < request.expires_at
        ):
            state = "closed"
            summary = (
                "approval.closed.invalidated"
                if selected_fact.cause == "invalidated"
                else "approval.closed.unknown"
            )
        else:
            state = "expired" if now >= request.expires_at else "pending"
        result.append(ProjectedApprovalRequest(request, state, reviewed_at, summary))
    return tuple(result)


def _require(condition: bool) -> None:
    if not condition:
        raise ValueError("invalid verified approval projection")


def _same_commitment(left: CommitmentValue, right: CommitmentValue) -> bool:
    return (
        left.algorithm == right.algorithm
        and left.key_id == right.key_id
        and hmac.compare_digest(left.value_b64, right.value_b64)
    )


def _time(value: object) -> None:
    _require(type(value) is datetime)
    stamp = cast(datetime, value)
    _require(stamp.tzinfo is not None and stamp.utcoffset() == timedelta(0))


def _fact(fact: VerifiedDecisionFacts, request: ApprovalRequestEvidence, now: datetime) -> None:
    _require(type(fact.decision) is str and type(fact.cause) is str)
    if fact.decision in {"approved", "rejected"}:
        _require(fact.cause == "human" and fact.closed_at is None)
        if fact.reviewed_at is not None:
            _time(fact.reviewed_at)
            _require(request.created_at <= fact.reviewed_at <= now)
            _require(fact.reviewed_at < request.expires_at)
    else:
        _require(fact.decision == "closed" and fact.cause in {"invalidated", "terminal_unknown"})
        _require(fact.reviewed_at is None and fact.closed_at is not None)
        _time(fact.closed_at)
        assert fact.closed_at is not None
        _require(request.created_at <= fact.closed_at <= now)


def _summary(request: ApprovalRequestEvidence) -> str:
    if request.key.namespace == "memory":
        # Exact underlying operations/kind were revalidated by the domain model.
        return "approval." + request.action
    if request.action in _REFERENCES | {"memory.propose", "memory.delete", "memory.export"}:
        _require(request.kind == "memory")
        return "approval.memory.action"
    if request.action in _ACTION_COPY:
        kind, summary = _ACTION_COPY[request.action]
        _require(request.kind == kind)
        return summary
    _require(request.action in _SENSITIVE_ACTIONS and request.kind == "sensitive_change")
    return "approval.sensitive.change"
