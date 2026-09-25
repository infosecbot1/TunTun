import base64
import hmac
from dataclasses import replace
from datetime import UTC, datetime, timedelta, timezone
from itertools import permutations
from uuid import UUID

import pytest
from tuntun_contracts.policy import AssuranceLevel
from tuntun_core.adapters.sqlcipher.owner_approval_history import (
    ApprovalHistoryVerificationKeys,
    VerifiedDecisionFacts,
    approval_history_snapshot_from_data,
    verify_approval_history,
)
from tuntun_core.api.owner_approval_projection import (
    ProjectedApprovalRequest,
    project_approval_requests,
)
from tuntun_core.services.actions.approval_evidence import (
    ApprovalClosureEvidence,
    ApprovalDecisionEvidence,
    ApprovalEvidenceCommitments,
    ApprovalRequestEvidence,
    ApprovalRequestKey,
    CommitmentValue,
)
from tuntun_core.services.actions.provider_registry import PHASE1_ACTION_PROVIDER_ACTIONS
from tuntun_core.services.identity.runtime import PrivateCommitmentService, Task1IdentityKeyMaterial

NOW = datetime(2026, 9, 22, tzinfo=UTC)
END = NOW + timedelta(minutes=5)
ACTOR, TARGET, HOUSE = UUID(int=2), UUID(int=3), UUID(int=1)
MATERIAL = Task1IdentityKeyMaterial(bytes(range(32)), "projection-test-v1")
SIGNER = ApprovalEvidenceCommitments(PrivateCommitmentService(MATERIAL))
MAC = CommitmentValue("HMAC-SHA-256", "projection-test-v1", base64.b64encode(b"x" * 32).decode())


def _request(
    action="timer.create",
    kind="sensitive_change",
    *,
    identifier=10,
    namespace="action",
    underlying=None,
):
    memory = namespace == "memory"
    reference = action in {
        "memory.approve",
        "memory.edit_approve",
        "memory.reject",
        "memory.expire",
    }
    intention = action == "memory.propose"
    return ApprovalRequestEvidence(
        key=ApprovalRequestKey(namespace, UUID(int=identifier), 1),
        household_id=HOUSE,
        actor_subject_id=ACTOR,
        actor_authority_generation=None if memory else 7,
        target_subject_id=ACTOR if memory or reference or intention else TARGET,
        resource_type="memory" if memory or kind == "memory" else "timer",
        resource_id=(None if action == "memory.create" else UUID(int=99))
        if memory
        else underlying.key.request_id
        if underlying is not None
        else UUID(int=99),
        resource_scope=None if memory else "synthetic:scope",
        session_id=UUID(int=4),
        turn_id=UUID(int=5),
        idempotency_key=UUID(int=identifier + 1000),
        origin=None if memory else "admin",
        created_at=NOW,
        expires_at=END,
        action=action,
        kind=kind,
        required_assurance=None if memory else AssuranceLevel.PASSKEY_VERIFIED,
        parameter_commitment=None if memory else MAC,
        policy_version=None if memory else "phase1-v1",
        policy_digest=None if memory else "a" * 64,
        risk="unavailable" if memory else "high",
        sensitivity="moderate",
        storage_impact="unavailable" if memory else "low",
        direct_target_count=1,
        memory_request=underlying.key if underlying is not None else None,
        memory_link_kind="reference" if reference else "intended_stage" if intention else None,
        memory_draft_commitment=MAC
        if memory
        else underlying.memory_draft_commitment
        if intention
        else None,
        memory_target_version=None if not memory or action == "memory.create" else 1,
        memory_source_sensitivity="personal" if memory else None,
    )


def _row(table, **values):
    return table, tuple(values.items())


def _envelope(value, kind):
    sealed = getattr(SIGNER, "seal_" + kind)(value)
    fields = dict(
        namespace=value.key.namespace,
        request_id=value.key.request_id,
        request_version=1,
        payload=sealed.payload,
        key_id=sealed.commitment.key_id,
        mac=sealed.commitment.value_b64,
    )
    if kind != "request":
        fields["record_kind"] = kind
    return _row("request_evidence" if kind == "request" else "event_evidence", **fields)


def _verified(*requests, states=None, at=NOW):
    """All normal positives cross real MAC authentication and C2 verification."""
    states = {} if states is None else states
    rows = []
    for request in requests:
        state, stamp = states.get(request.key, ("pending", None))
        memory = request.key.namespace == "memory"
        human = state in {"approved", "rejected"}
        receipt = UUID(int=request.key.request_id.int + 2000)
        common = dict(
            request_id=request.key.request_id,
            version=1,
            household_id=request.household_id,
            actor_subject_id=request.actor_subject_id,
            session_id=request.session_id,
            turn_id=request.turn_id,
            idempotency_key=request.idempotency_key,
            created_at=request.created_at,
            expires_at=request.expires_at,
            approval_evidence_format=1,
        )
        if memory:
            rows.append(
                _row(
                    "memory",
                    **common,
                    target_subject_id=request.target_subject_id,
                    operation=request.action.removeprefix("memory."),
                    target_memory_id=request.resource_id,
                    expected_memory_version=request.memory_target_version,
                    sensitivity=request.memory_source_sensitivity,
                    status=state if human else "pending",
                    decided_at=stamp if human else None,
                    decided_by_subject_id=ACTOR if human else None,
                    decision_grant_id=UUID(int=8) if human else None,
                )
            )
        else:
            rows.append(
                _row(
                    "action",
                    **common,
                    actor_authority_generation=request.actor_authority_generation,
                    resource_type=request.resource_type,
                    resource_id=request.resource_id,
                    resource_scope=request.resource_scope,
                    origin=request.origin,
                    action=request.action,
                    required_assurance=request.required_assurance.value,
                    policy_version=request.policy_version,
                    parameter_commitment_key_id=MAC.key_id,
                    parameter_commitment_hmac=b"x" * 32,
                    status="executed" if human else "pending",
                    execution_receipt_id=receipt if human else None,
                )
            )
        rows.append(_envelope(request, "request"))
        if human:
            rows.append(
                _envelope(
                    ApprovalDecisionEvidence(
                        key=request.key,
                        household_id=HOUSE,
                        request_commitment=SIGNER.seal_request(request).commitment,
                        decision=state,
                        cause="direct_memory_decision" if memory else "accepted_action",
                        actor_subject_id=ACTOR,
                        reviewed_at=stamp,
                        grant_consumed_at=stamp,
                        grant_id=UUID(int=8),
                        decision_action_id=None if memory else request.key.request_id,
                        claim_id=None,
                        receipt_id=None if memory else receipt,
                        enrollment_id=UUID(int=88) if request.action == "identity.enroll" else None,
                    ),
                    "decision",
                )
            )
        elif state == "closed":
            rows.append(
                _envelope(
                    ApprovalClosureEvidence(
                        request.key,
                        HOUSE,
                        SIGNER.seal_request(request).commitment,
                        "subject_revoked",
                        None,
                        stamp,
                    ),
                    "closure",
                )
            )
    return verify_approval_history(
        approval_history_snapshot_from_data((HOUSE, at, tuple(rows))),
        keys=ApprovalHistoryVerificationKeys(MATERIAL),
    )


def test_empty_verified_history_projects_exact_empty_tuple():
    now = datetime(2026, 9, 22, tzinfo=UTC)
    history = verify_approval_history(
        approval_history_snapshot_from_data((UUID(int=1), now, ())),
        keys=ApprovalHistoryVerificationKeys(
            Task1IdentityKeyMaterial(bytes(range(32)), "projection-test-v1")
        ),
    )
    assert project_approval_requests(history, now=now) == ()


@pytest.mark.parametrize(
    "action,kind,summary",
    [
        ("timer.create", "sensitive_change", "approval.sensitive.change"),
        ("identity.enroll", "identity_enrollment", "approval.identity.enroll"),
        ("identity.enrollment.cancel", "identity_enrollment", "approval.identity.cancel"),
        ("budget.change", "budget", "approval.budget.change"),
        ("provider.review", "provider", "approval.provider.review"),
        ("provider.configure", "provider", "approval.provider.configure"),
        ("memory.export", "memory", "approval.memory.action"),
        ("memory.delete", "memory", "approval.memory.action"),
    ],
)
def test_all_action_kinds_keep_signed_metadata_and_finite_copy(action, kind, summary):
    request = _request(action, kind)
    (result,) = project_approval_requests(_verified(request), now=NOW)
    assert type(result) is ProjectedApprovalRequest
    assert result == ProjectedApprovalRequest(request, "pending", None, summary)
    assert result.request.actor_subject_id != result.request.target_subject_id
    assert "guardian_review" not in result.summary


@pytest.mark.parametrize("operation", ["create", "replace", "delete"])
@pytest.mark.parametrize("state", ["pending", "approved", "rejected", "expired", "closed"])
def test_memory_lifecycle_and_unknown_signed_bands(operation, state):
    request = _request("memory." + operation, "memory", namespace="memory")
    stamp = NOW + timedelta(seconds=1)
    states = {} if state in {"pending", "expired"} else {request.key: (state, stamp)}
    observed = END if state == "expired" else stamp
    (result,) = project_approval_requests(
        _verified(request, states=states, at=observed), now=observed
    )
    assert result.state == state
    assert result.reviewed_at == (stamp if state in {"approved", "rejected"} else None)
    assert result.summary == (
        "approval.closed.invalidated" if state == "closed" else "approval.memory." + operation
    )
    assert result.request.risk == "unavailable" and result.request.storage_impact == "unavailable"


@pytest.mark.parametrize("offset,state", [(-1, "closed"), (0, "expired"), (1, "expired")])
def test_closure_deadline_boundary(offset, state):
    request = _request()
    closed_at = END + timedelta(microseconds=offset)
    (result,) = project_approval_requests(
        _verified(
            request, states={request.key: ("closed", closed_at)}, at=END + timedelta(seconds=1)
        ),
        now=END + timedelta(seconds=1),
    )
    assert result.state == state and result.reviewed_at is None
    assert result.summary == (
        "approval.closed.invalidated" if state == "closed" else "approval.sensitive.change"
    )


def test_original_approval_review_survives_deadline_and_later_observation():
    request = _request()
    stamp = NOW + timedelta(seconds=1)
    history = _verified(request, states={request.key: ("approved", stamp)}, at=END)
    (result,) = project_approval_requests(history, now=END + timedelta(days=1))
    assert result.state == "approved" and result.reviewed_at == stamp


def test_expiry_equality_and_nullable_known_historical_review():
    request = _request()
    history = _verified(request)
    assert (
        project_approval_requests(history, now=END - timedelta(microseconds=1))[0].state
        == "pending"
    )
    assert project_approval_requests(history, now=END)[0].state == "expired"
    reviewed = _verified(request, states={request.key: ("approved", NOW)}, at=NOW)
    # C2 currently emits known times. Exercise its declared nullable output type,
    # not a claim that a legacy producer cohort has already been admitted.
    unknown = replace(reviewed, decisions=(replace(reviewed.decisions[0], reviewed_at=None),))
    assert project_approval_requests(unknown, now=END)[0].reviewed_at is None


def test_multiple_exact_support_actions_fold_without_overriding_memory_state():
    memory = _request("memory.create", "memory", namespace="memory")
    actions = tuple(
        _request(action, "memory", identifier=20 + index, underlying=memory)
        for index, action in enumerate(
            ("memory.approve", "memory.edit_approve", "memory.reject", "memory.expire")
        )
    )
    history = _verified(memory, *actions)
    result = project_approval_requests(history, now=NOW)
    assert result == (ProjectedApprovalRequest(memory, "pending", None, "approval.memory.create"),)


@pytest.mark.parametrize(
    ("support_action", "underlying_state"),
    [
        ("memory.approve", "rejected"),
        ("memory.edit_approve", "rejected"),
        ("memory.reject", "approved"),
    ],
)
def test_authenticated_accepted_support_never_overrides_underlying_decision(
    support_action, underlying_state
):
    memory = _request("memory.create", "memory", namespace="memory")
    support = _request(support_action, "memory", identifier=20, underlying=memory)
    reviewed = NOW + timedelta(seconds=1)
    history = _verified(
        memory,
        support,
        states={memory.key: (underlying_state, reviewed), support.key: ("approved", reviewed)},
        at=reviewed,
    )

    (result,) = project_approval_requests(history, now=reviewed)

    assert result.request == memory
    assert result.state == underlying_state
    assert result.reviewed_at == reviewed


@pytest.mark.parametrize("observed", [END, END + timedelta(microseconds=1)])
def test_authenticated_elapsed_support_never_expires_live_underlying(observed):
    memory = replace(
        _request("memory.create", "memory", namespace="memory"),
        expires_at=END + timedelta(minutes=1),
    )
    support = _request("memory.expire", "memory", identifier=20, underlying=memory)
    history = _verified(memory, support, at=observed)

    (result,) = project_approval_requests(history, now=observed)

    assert result.request == memory
    assert result.state == "pending"


def test_intended_draft_binding_uses_real_constant_time_comparison(monkeypatch):
    memory = _request("memory.create", "memory", namespace="memory")
    intention = _request("memory.propose", "memory", identifier=20, underlying=memory)
    history = _verified(memory, intention)
    calls = []
    original = hmac.compare_digest

    def observe(left, right):
        calls.append((left, right))
        return original(left, right)

    monkeypatch.setattr(hmac, "compare_digest", observe)

    assert project_approval_requests(history, now=NOW)[0].request == memory
    assert memory.memory_draft_commitment is not None
    digest = memory.memory_draft_commitment.value_b64
    assert (digest, digest) in calls


def test_intended_stage_matches_exact_draft_or_remains_independent():
    memory = _request("memory.create", "memory", namespace="memory")
    intention = _request("memory.propose", "memory", identifier=20, underlying=memory)
    result = project_approval_requests(_verified(memory, intention), now=NOW)
    assert tuple(item.request for item in result) == (memory,)
    (independent,) = project_approval_requests(_verified(intention), now=NOW)
    assert independent.request == intention and independent.summary == "approval.memory.action"


def test_independent_record_and_enrollment_actions_are_not_prefix_folded():
    requests = tuple(
        _request(action, kind, identifier=20 + index)
        for index, (action, kind) in enumerate(
            [
                ("memory.delete", "memory"),
                ("memory.export", "memory"),
                ("identity.enroll", "identity_enrollment"),
                ("identity.enrollment.cancel", "identity_enrollment"),
            ]
        )
    )
    assert len(project_approval_requests(_verified(*requests), now=NOW)) == 4


def test_deterministic_ordering_over_input_permutations_and_namespaces():
    requests = (
        _request(identifier=20),
        _request(identifier=10),
        _request("memory.create", "memory", namespace="memory", identifier=10),
    )
    history = _verified(*requests)
    for ordered in permutations(history.requests):
        projected = project_approval_requests(replace(history, requests=ordered), now=NOW)
        assert [item.request.key for item in projected] == [
            requests[1].key,
            requests[0].key,
            requests[2].key,
        ]


@pytest.mark.parametrize(
    "damage",
    [
        "requests_list",
        "facts_list",
        "duplicate_request",
        "duplicate_fact",
        "dangling",
        "future_review",
        "review_at_expiry",
        "future_request",
        "human_closed_time",
        "closed_review",
        "unknown_cause",
        "unknown_kind_action",
    ],
)
def test_whole_input_rejects_forged_or_incoherent_history(damage):
    request = _request()
    history = _verified(request, states={request.key: ("approved", NOW)}, at=NOW)
    fact = history.decisions[0]
    if damage == "requests_list":
        history = replace(history, requests=list(history.requests))
    elif damage == "facts_list":
        history = replace(history, decisions=list(history.decisions))
    elif damage == "duplicate_request":
        history = replace(history, requests=(request, request))
    elif damage == "duplicate_fact":
        history = replace(history, decisions=(fact, fact))
    elif damage == "dangling":
        history = replace(
            history, decisions=(replace(fact, key=ApprovalRequestKey("action", UUID(int=999), 1)),)
        )
    elif damage == "future_request":
        history = replace(
            history, requests=(replace(request, created_at=NOW + timedelta(seconds=1)),)
        )
    elif damage == "unknown_kind_action":
        history = replace(history, requests=(replace(request, kind="provider"),))
    else:
        changes = {
            "future_review": dict(reviewed_at=NOW + timedelta(seconds=1)),
            "review_at_expiry": dict(reviewed_at=END),
            "human_closed_time": dict(closed_at=NOW),
            "closed_review": dict(decision="closed", cause="invalidated", closed_at=NOW),
            "unknown_cause": dict(cause="fabricated"),
        }[damage]
        history = replace(history, decisions=(replace(fact, **changes),))
    with pytest.raises((TypeError, ValueError)):
        project_approval_requests(history, now=NOW)


@pytest.mark.parametrize("damage", ["missing", "target", "household", "commitment", "version"])
def test_invalid_relation_rejected_even_when_support_action_would_be_folded(damage):
    memory = _request("memory.create", "memory", namespace="memory")
    intention = _request(
        "memory.propose" if damage == "commitment" else "memory.approve",
        "memory",
        identifier=20,
        underlying=memory,
    )
    history = _verified(memory, intention)
    if damage == "missing":
        history = replace(history, requests=(intention,))
    else:
        changes = {
            "target": dict(target_subject_id=TARGET),
            "household": dict(household_id=UUID(int=99)),
            "commitment": dict(
                memory_draft_commitment=replace(MAC, value_b64=base64.b64encode(b"z" * 32).decode())
            ),
        }
        if damage == "version":
            object.__setattr__(intention.memory_request, "version", 2)
            changed = intention
        else:
            changed = replace(intention, **changes[damage])
        history = replace(history, requests=(memory, changed))
    with pytest.raises((TypeError, ValueError)):
        project_approval_requests(history, now=NOW)


@pytest.mark.parametrize("stamp,state", [(NOW, "closed"), (END, "expired"), (None, None)])
def test_terminal_unknown_needs_known_time_and_never_invents_deadline_order(stamp, state):
    request = _request()
    history = _verified(request, states={request.key: ("closed", NOW)}, at=END)
    # Current C2 emits invalidated. Exercise the declared terminal_unknown value
    # without claiming an additional legacy authentication path exists.
    fact = replace(history.decisions[0], cause="terminal_unknown", closed_at=stamp)
    history = replace(history, decisions=(fact,))
    if stamp is None:
        with pytest.raises(ValueError):
            project_approval_requests(history, now=END)
    else:
        (result,) = project_approval_requests(history, now=END)
        assert result.state == state and result.reviewed_at is None
        assert result.summary == (
            "approval.closed.unknown" if state == "closed" else "approval.sensitive.change"
        )


@pytest.mark.parametrize(
    "now",
    [
        None,
        "2026-09-22T00:00:00Z",
        NOW.replace(tzinfo=None),
        NOW.replace(tzinfo=timezone(timedelta(hours=1))),
    ],
)
def test_now_requires_exact_aware_zero_offset_datetime(now):
    with pytest.raises((TypeError, ValueError)):
        project_approval_requests(_verified(), now=now)


@pytest.mark.parametrize(
    "damage",
    [
        "request_object",
        "fact_object",
        "forged_key",
        "forged_field",
        "unknown_action",
        "preemptive",
        "future_closure",
    ],
)
def test_boundary_revalidates_exact_domain_objects_without_returning_partial_rows(damage):
    request = _request()
    history = _verified(request)
    if damage == "request_object":
        history = replace(history, requests=(object(),))
    elif damage == "fact_object":
        history = replace(history, decisions=(object(),))
    elif damage == "forged_key":
        object.__setattr__(history.requests[0].key, "version", True)
    elif damage == "forged_field":
        object.__setattr__(history.requests[0], "direct_target_count", True)
    elif damage in {"unknown_action", "preemptive"}:
        changed = replace(
            request, action="private.unsupported" if damage == "unknown_action" else "privacy.on"
        )
        history = replace(
            history,
            requests=(
                *history.requests,
                replace(changed, key=ApprovalRequestKey("action", UUID(int=999), 1)),
            ),
        )
    else:
        history = replace(
            history,
            decisions=(
                VerifiedDecisionFacts(
                    request.key, "closed", None, NOW + timedelta(seconds=1), "invalidated"
                ),
            ),
        )
    with pytest.raises((TypeError, ValueError)):
        project_approval_requests(history, now=NOW)


def test_invalid_support_fact_is_validated_before_its_request_is_folded():
    memory = _request("memory.create", "memory", namespace="memory")
    action = _request("memory.expire", "memory", identifier=20, underlying=memory)
    history = _verified(memory, action)
    broken = VerifiedDecisionFacts(action.key, "approved", END, None, "human")
    with pytest.raises(ValueError):
        project_approval_requests(replace(history, decisions=(broken,)), now=END)


def test_no_page_cap_or_private_text_and_original_request_objects_are_preserved():
    requests = tuple(_request(identifier=100 + index) for index in range(101))
    projected = project_approval_requests(_verified(*requests), now=NOW)
    assert len(projected) == 101
    assert all(item.summary == "approval.sensitive.change" for item in projected)
    assert all(
        "guardian_review" not in item.summary and "synthetic" not in item.summary
        for item in projected
    )


def test_finite_projection_partition_exhausts_current_producer_actions():
    from tuntun_core.api import owner_approval_projection as projection
    from tuntun_core.services.actions.proposals import _APPROVAL_KINDS

    memory = {
        "memory.propose",
        "memory.approve",
        "memory.edit_approve",
        "memory.reject",
        "memory.expire",
        "memory.delete",
        "memory.export",
    }
    identity = {"identity.enroll", "identity.enrollment.cancel"}
    provider = {"provider.review", "provider.configure"}
    budget = {"budget.change"}
    sensitive = PHASE1_ACTION_PROVIDER_ACTIONS - memory - identity - provider - budget
    cohorts = (memory, identity, provider, budget, sensitive)
    assert sum(map(len, cohorts)) == len(set().union(*cohorts))
    assert set().union(*cohorts) == PHASE1_ACTION_PROVIDER_ACTIONS
    assert memory - {"memory.propose", "memory.delete", "memory.export"} == projection._REFERENCES
    assert sensitive == projection._SENSITIVE_ACTIONS
    assert projection._ACTION_COPY == {
        "identity.enroll": ("identity_enrollment", "approval.identity.enroll"),
        "identity.enrollment.cancel": ("identity_enrollment", "approval.identity.cancel"),
        "budget.change": ("budget", "approval.budget.change"),
        "provider.review": ("provider", "approval.provider.review"),
        "provider.configure": ("provider", "approval.provider.configure"),
    }
    actual_memory = projection._REFERENCES | {"memory.propose", "memory.delete", "memory.export"}
    actual_special = set(projection._ACTION_COPY)
    actual_sensitive = projection._SENSITIVE_ACTIONS
    assert sum(map(len, (actual_memory, actual_special, actual_sensitive))) == len(
        actual_memory | actual_special | actual_sensitive
    )
    actual_kinds = (
        dict.fromkeys(actual_memory, "memory")
        | {action: kind for action, (kind, _) in projection._ACTION_COPY.items()}
        | dict.fromkeys(actual_sensitive, "sensitive_change")
    )
    assert actual_kinds == _APPROVAL_KINDS

    for index, action in enumerate(sorted(PHASE1_ACTION_PROVIDER_ACTIONS), start=100):
        kind = (
            "memory"
            if action in memory
            else "identity_enrollment"
            if action in identity
            else "provider"
            if action in provider
            else "budget"
            if action in budget
            else "sensitive_change"
        )
        if action in {
            "memory.propose",
            "memory.approve",
            "memory.edit_approve",
            "memory.reject",
            "memory.expire",
        }:
            underlying = _request(
                "memory.create", "memory", namespace="memory", identifier=index + 1000
            )
            request = _request(action, kind, identifier=index, underlying=underlying)
            (projected,) = project_approval_requests(_verified(underlying, request), now=NOW)
            assert projected.request == underlying
        else:
            request = _request(action, kind, identifier=index)
            (projected,) = project_approval_requests(_verified(request), now=NOW)
            assert projected.request == request
