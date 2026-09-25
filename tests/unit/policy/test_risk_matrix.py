from __future__ import annotations

from datetime import UTC, datetime
from importlib.resources import files
from pathlib import Path
from types import SimpleNamespace
from typing import cast
from uuid import uuid4

import pytest
from tuntun_contracts.actions import (
    ACTION_RESOURCE_TYPE_BY_NAME,
    MemoryActionDraft,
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
from tuntun_core.services.policy.assurance import assurance_satisfies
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


def _registry_document() -> dict[str, object]:
    registry = ActionRegistry.default()
    return {
        "version": registry.version,
        "actions": {
            name: {
                "risk": rule.risk.value,
                "assurance": rule.assurance.value,
                "mode": rule.mode,
                "allowed_profiles": sorted(item.value for item in rule.allowed_profile_classes),
            }
            for name in sorted(registry.names())
            for rule in (registry.get(name),)
            if rule is not None
        },
    }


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


def _memory_request(
    *,
    assurance: AssuranceLevel,
    proposal_required_assurance: object | None = None,
) -> PolicyRequest:
    household_id = uuid4()
    subject_id = uuid4()
    memory_proposal_id = uuid4()
    request = PolicyRequest(
        household_id=household_id,
        subject_id=subject_id,
        action=MemoryActionDraft(
            proposal_id=uuid4(),
            schema_version="1.0",
            action_name="memory.approve",
            resource_type="memory",
            resource_id=memory_proposal_id,
            parameters_commitment=_commitment(),
            uncertainty_micros=0,
            expires_at=_NOW,
            idempotency_key=uuid4(),
            subject_id=subject_id,
            proposal_id_ref=memory_proposal_id,
            expected_version=1,
            decision="approve",
        ),
        requested_risk=RiskTier.MEDIUM,
        assurance=assurance,
    )
    if proposal_required_assurance is None:
        return request
    return request.model_copy(update={"proposal_required_assurance": proposal_required_assurance})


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
async def test_proposal_floor_steps_pin_up_to_passkey_and_allows_passkey() -> None:
    engine = PolicyEngine(ActionRegistry.default(), _Profiles(ProfileClass.ADULT), _Clock())

    step_up = await engine.decide(
        _memory_request(
            assurance=AssuranceLevel.PIN_VERIFIED,
            proposal_required_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )
    allowed = await engine.decide(
        _memory_request(
            assurance=AssuranceLevel.PASSKEY_VERIFIED,
            proposal_required_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )

    assert (step_up.effect, step_up.required_assurance) == (
        PolicyEffect.STEP_UP,
        AssuranceLevel.PASSKEY_VERIFIED,
    )
    assert allowed.effect is PolicyEffect.ALLOW


@pytest.mark.asyncio
async def test_recovery_cannot_substitute_for_proposal_passkey_floor() -> None:
    engine = PolicyEngine(ActionRegistry.default(), _Profiles(ProfileClass.ADULT), _Clock())

    decision = await engine.decide(
        _memory_request(
            assurance=AssuranceLevel.RECOVERY_VERIFIED,
            proposal_required_assurance=AssuranceLevel.PASSKEY_VERIFIED,
        )
    )

    assert (decision.effect, decision.required_assurance) == (
        PolicyEffect.STEP_UP,
        AssuranceLevel.PASSKEY_VERIFIED,
    )


@pytest.mark.asyncio
async def test_policy_engine_denies_constructed_invalid_proposal_floor() -> None:
    profiles = _Profiles(ProfileClass.ADULT)
    engine = PolicyEngine(ActionRegistry.default(), profiles, _Clock())

    decision = await engine.decide(
        _memory_request(
            assurance=AssuranceLevel.PIN_VERIFIED,
            proposal_required_assurance="biometric",
        )
    )

    assert decision.effect is PolicyEffect.DENY
    assert decision.reason_code == "invalid_policy_request"
    assert profiles.calls == []


@pytest.mark.parametrize(
    ("actual", "required", "satisfies"),
    (
        (AssuranceLevel.GUEST, AssuranceLevel.GUEST, True),
        (AssuranceLevel.IDENTIFIED, AssuranceLevel.GUEST, True),
        (AssuranceLevel.CONFIRMED, AssuranceLevel.IDENTIFIED, True),
        (AssuranceLevel.PIN_VERIFIED, AssuranceLevel.CONFIRMED, True),
        (AssuranceLevel.PASSKEY_VERIFIED, AssuranceLevel.PIN_VERIFIED, True),
        (AssuranceLevel.CONFIRMED, AssuranceLevel.PIN_VERIFIED, False),
        (AssuranceLevel.RECOVERY_VERIFIED, AssuranceLevel.RECOVERY_VERIFIED, True),
        (AssuranceLevel.RECOVERY_VERIFIED, AssuranceLevel.PASSKEY_VERIFIED, False),
        (AssuranceLevel.RECOVERY_VERIFIED, AssuranceLevel.CONFIRMED, False),
        (AssuranceLevel.PASSKEY_VERIFIED, AssuranceLevel.RECOVERY_VERIFIED, False),
    ),
)
def test_assurance_satisfies_keeps_recovery_exact_only(
    actual: AssuranceLevel,
    required: AssuranceLevel,
    satisfies: bool,
) -> None:
    assert assurance_satisfies(actual, required) is satisfies


@pytest.mark.asyncio
async def test_recovery_assurance_does_not_satisfy_ordinary_or_passkey_policy() -> None:
    registry = ActionRegistry.default()
    adult_engine = PolicyEngine(registry, _Profiles(ProfileClass.ADULT), _Clock())
    owner_engine = PolicyEngine(registry, _Profiles(ProfileClass.OWNER), _Clock())

    ordinary = await adult_engine.decide(_timer_request(assurance=AssuranceLevel.RECOVERY_VERIFIED))
    passkey = await owner_engine.decide(
        PolicyRequest(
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
            assurance=AssuranceLevel.RECOVERY_VERIFIED,
        )
    )

    assert (ordinary.effect, ordinary.required_assurance) == (
        PolicyEffect.STEP_UP,
        AssuranceLevel.CONFIRMED,
    )
    assert (passkey.effect, passkey.required_assurance) == (
        PolicyEffect.STEP_UP,
        AssuranceLevel.PASSKEY_VERIFIED,
    )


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
    document = _registry_document()
    actions = cast(dict[str, object], document["actions"])
    del actions["timer.create"]

    with pytest.raises(ValueError, match="exact coverage"):
        ActionRegistry(document)


@pytest.mark.parametrize(
    ("document", "message"),
    (
        ({}, "fields are not exact"),
        ({"version": "phase1-v1", "actions": {}, "extra": True}, "fields are not exact"),
        ({"version": "", "actions": {}}, "policy version is invalid"),
        ({"version": "phase1-v1", "actions": []}, "policy actions must be a mapping"),
    ),
)
def test_registry_rejects_malformed_policy_document_boundaries(
    document: dict[str, object],
    message: str,
) -> None:
    with pytest.raises(ValueError, match=message):
        ActionRegistry(document)


@pytest.mark.parametrize(
    ("action_name", "mutate", "message"),
    (
        (
            "timer.create",
            lambda rule: rule.update({"extra": "field"}),
            "fields are not closed",
        ),
        (
            "timer.create",
            lambda rule: rule.pop("risk"),
            "action rule is incomplete",
        ),
        (
            "timer.create",
            lambda rule: rule.update({"mode": "read_only"}),
            "mode disagrees",
        ),
        (
            "timer.create",
            lambda rule: rule.update({"mode": 1}),
            "policy action mode is invalid",
        ),
        (
            "timer.create",
            lambda rule: rule.update({"allowed_profiles": []}),
            "requires allowed profiles",
        ),
        (
            "timer.create",
            lambda rule: rule.update({"allowed_profiles": ["adult", "adult"]}),
            "repeats an allowed profile",
        ),
        (
            "timer.create",
            lambda rule: rule.update({"risk": "cosmic"}),
            "contains an invalid enum",
        ),
        (
            "privacy.on",
            lambda rule: rule.update({"assurance": "confirmed"}),
            "non-mutating actions cannot request step-up",
        ),
    ),
)
def test_registry_rejects_closed_rule_boundary_violations(
    action_name: str,
    mutate,
    message: str,
) -> None:
    document = _registry_document()
    actions = cast(dict[str, object], document["actions"])
    rule = cast(dict[str, object], actions[action_name])
    mutate(rule)

    with pytest.raises(ValueError, match=message):
        ActionRegistry(document)


def test_registry_rejects_non_string_action_name_and_non_mapping_rule() -> None:
    class _ActionName(str):
        pass

    document = _registry_document()
    actions = cast(dict[object, object], document["actions"])
    timer_rule = actions.pop("timer.create")
    actions[_ActionName("timer.create")] = timer_rule

    with pytest.raises(ValueError, match="policy action rule is invalid"):
        ActionRegistry(document)

    document = _registry_document()
    actions = cast(dict[str, object], document["actions"])
    actions["timer.create"] = []

    with pytest.raises(ValueError, match="policy action rule is invalid"):
        ActionRegistry(document)


def test_registry_rejects_draft_adapter_set_that_is_not_closed() -> None:
    with pytest.raises(ValueError, match="exact coverage"):
        ActionRegistry(_registry_document(), draft_adapters={})


def test_registry_loaders_fail_closed_for_invalid_sources(tmp_path: Path) -> None:
    with pytest.raises(ValueError, match="policy document could not be loaded"):
        ActionRegistry.from_text(": [")

    with pytest.raises(ValueError, match="policy document must be a mapping"):
        ActionRegistry.from_text("[]")

    with pytest.raises(ValueError, match="policy document could not be loaded"):
        ActionRegistry.from_path(tmp_path / "missing.yaml")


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
