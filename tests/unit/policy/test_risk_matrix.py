from __future__ import annotations

from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_contracts.actions import (
    ACTION_RESOURCE_TYPE_BY_NAME,
    ProviderActionDraft,
    SafetyActionDraft,
    TimerCreateActionDraft,
)
from tuntun_contracts.base import Commitment
from tuntun_contracts.policy import (
    AssuranceLevel,
    PolicyEffect,
    PolicyRequest,
    RiskTier,
)
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.policy.engine import PolicyEngine

_NOW = datetime(2026, 9, 4, 12, 0, tzinfo=UTC)
_PROJECT_ROOT = Path(__file__).resolve().parents[3]


class _Clock:
    def now(self) -> datetime:
        return _NOW


class _Profiles:
    def __init__(self, profile_class: ProfileClass) -> None:
        self.profile_class = profile_class
        self.calls: list[tuple[object, object]] = []

    async def current_policy_class(self, household_id, subject_id):
        self.calls.append((household_id, subject_id))
        return self.profile_class

    async def current_policy_class_in_uow(self, uow, household_id, subject_id):
        self.calls.append((household_id, subject_id))
        return self.profile_class


def _commitment() -> Commitment:
    return Commitment(
        algorithm="HMAC-SHA-256",
        key_id="test-key",
        value_b64="AAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAAA=",
    )


def _timer_request(
    *,
    assurance: AssuranceLevel,
    requested_risk: RiskTier = RiskTier.LOW,
) -> PolicyRequest:
    household_id = uuid4()
    subject_id = uuid4()
    timer_id = uuid4()
    return PolicyRequest(
        household_id=household_id,
        subject_id=subject_id,
        action=TimerCreateActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="timer.create",
            resource_type="timer",
            resource_id=timer_id,
            parameters_commitment=_commitment(),
            uncertainty_micros=0,
            expires_at=_NOW,
            idempotency_key=uuid4(),
            duration_seconds=60,
            label="tea",
        ),
        requested_risk=requested_risk,
        assurance=assurance,
    )


def _safety_request(action_name: str) -> PolicyRequest:
    return PolicyRequest(
        household_id=uuid4(),
        subject_id=None,
        action=SafetyActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name=action_name,
            resource_type=ACTION_RESOURCE_TYPE_BY_NAME[action_name],
            resource_id=None,
            parameters_commitment=_commitment(),
            uncertainty_micros=0,
            expires_at=_NOW,
            idempotency_key=uuid4(),
            reason_code="spoken_request",
        ),
        requested_risk=RiskTier.PERSONALIZATION,
        assurance=AssuranceLevel.GUEST,
    )


def test_default_registry_has_exact_contract_action_coverage() -> None:
    registry = ActionRegistry.default()

    assert registry.names() == frozenset(ACTION_RESOURCE_TYPE_BY_NAME)
    assert all(registry.draft_adapter(name) is not None for name in registry.names())
    assert all(registry.get(name).allowed_profile_classes for name in registry.names())


def test_packaged_default_policy_matches_repository_source() -> None:
    packaged = files("tuntun_core").joinpath("_policy_assets/default.yaml")
    repository = _PROJECT_ROOT / "config" / "policies" / "default.yaml"

    assert packaged.read_bytes() == repository.read_bytes()


@pytest.mark.asyncio
async def test_timer_create_steps_up_then_allows_exact_confirmation() -> None:
    profiles = _Profiles(ProfileClass.ADULT)
    engine = PolicyEngine(ActionRegistry.default(), profiles, _Clock())

    step_up = await engine.decide(_timer_request(assurance=AssuranceLevel.IDENTIFIED))
    allowed = await engine.decide(_timer_request(assurance=AssuranceLevel.CONFIRMED))

    assert (step_up.effect, step_up.required_assurance) == (
        PolicyEffect.STEP_UP,
        AssuranceLevel.CONFIRMED,
    )
    assert allowed.effect is PolicyEffect.ALLOW
    assert allowed.required_assurance is None


@pytest.mark.asyncio
@pytest.mark.parametrize("action_name", ("privacy.on", "mute", "stop"))
async def test_preemptive_safety_actions_allow_guest(action_name: str) -> None:
    engine = PolicyEngine(ActionRegistry.default(), _Profiles(ProfileClass.GUEST), _Clock())

    decision = await engine.decide(_safety_request(action_name))

    assert decision.effect is PolicyEffect.ALLOW
    assert decision.required_assurance is None


@pytest.mark.asyncio
async def test_guest_cannot_mutate_with_forged_strong_assurance() -> None:
    engine = PolicyEngine(ActionRegistry.default(), _Profiles(ProfileClass.GUEST), _Clock())

    decision = await engine.decide(_timer_request(assurance=AssuranceLevel.PASSKEY_VERIFIED))

    assert decision.effect is PolicyEffect.DENY
    assert decision.reason_code == "guest_mutation_denied"
    assert decision.required_assurance is None


@pytest.mark.asyncio
async def test_requested_risk_can_only_raise_required_assurance() -> None:
    engine = PolicyEngine(ActionRegistry.default(), _Profiles(ProfileClass.ADULT), _Clock())

    decision = await engine.decide(
        _timer_request(
            assurance=AssuranceLevel.CONFIRMED,
            requested_risk=RiskTier.HIGH,
        )
    )

    assert decision.effect is PolicyEffect.STEP_UP
    assert decision.required_assurance is AssuranceLevel.PASSKEY_VERIFIED


@pytest.mark.asyncio
async def test_unknown_action_is_denied_without_profile_lookup() -> None:
    profiles = _Profiles(ProfileClass.OWNER)
    engine = PolicyEngine(ActionRegistry.default(), profiles, _Clock())
    request = SimpleNamespace(
        household_id=uuid4(),
        subject_id=uuid4(),
        action=SimpleNamespace(action_name="unknown.action"),
        requested_risk=RiskTier.HIGH,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
    )

    decision = await engine.decide(request)

    assert decision.effect is PolicyEffect.DENY
    assert decision.reason_code == "unknown_action"
    assert profiles.calls == []


@pytest.mark.asyncio
async def test_owner_only_action_denies_non_owner_before_assurance() -> None:
    registry = ActionRegistry.default()
    engine = PolicyEngine(registry, _Profiles(ProfileClass.ADULT), _Clock())
    request = PolicyRequest(
        household_id=uuid4(),
        subject_id=uuid4(),
        action=ProviderActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="provider.configure",
            resource_type="provider",
            resource_id=None,
            parameters_commitment=_commitment(),
            uncertainty_micros=0,
            expires_at=_NOW,
            idempotency_key=uuid4(),
            provider="openai",
            enabled=True,
            review_record_id=uuid4(),
            expected_provider_version=1,
        ),
        requested_risk=RiskTier.HIGH,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
    )

    decision = await engine.decide(request)

    assert decision.effect is PolicyEffect.DENY
    assert decision.reason_code == "owner_profile_required"
    assert decision.required_assurance is None


def test_registry_rejects_missing_or_extra_actions() -> None:
    registry = ActionRegistry.default()
    document = {
        "version": registry.version,
        "actions": {
            name: {
                "risk": rule.risk.value,
                "assurance": rule.assurance.value,
                "mode": rule.mode,
                "allowed_profiles": [item.value for item in rule.allowed_profile_classes],
            }
            for name in registry.names()
            if name != "timer.create"
            for rule in (registry.get(name),)
            if rule is not None
        },
    }

    with pytest.raises(ValueError, match="exact coverage"):
        ActionRegistry(document)


@pytest.mark.asyncio
async def test_registered_action_requires_its_exact_validated_draft_type() -> None:
    profiles = _Profiles(ProfileClass.ADULT)
    engine = PolicyEngine(ActionRegistry.default(), profiles, _Clock())
    malformed = PolicyRequest.model_construct(
        household_id=uuid4(),
        subject_id=uuid4(),
        action=SimpleNamespace(action_name="timer.create"),
        requested_risk=RiskTier.LOW,
        assurance=AssuranceLevel.PASSKEY_VERIFIED,
    )

    decision = await engine.decide(malformed)

    assert decision.effect is PolicyEffect.DENY
    assert decision.reason_code == "invalid_action_draft"
    assert profiles.calls == []
