from __future__ import annotations

from datetime import datetime, timedelta
from typing import Protocol
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.policy import (
    AssuranceLevel,
    PolicyDecision,
    PolicyEffect,
    PolicyRequest,
    RiskTier,
)
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.policy.assurance import assurance_satisfies, required_assurance_floor
from tuntun_core.services.transactions.identity_uow import IdentityUnitOfWork

from .action_registry import ActionRegistry, ActionRule
from .risk_classifier import effective_risk

_RISK_ASSURANCE = {
    RiskTier.PERSONALIZATION: AssuranceLevel.IDENTIFIED,
    RiskTier.LOW: AssuranceLevel.CONFIRMED,
    RiskTier.MEDIUM: AssuranceLevel.PIN_VERIFIED,
    RiskTier.HIGH: AssuranceLevel.PASSKEY_VERIFIED,
}
_DECISION_TTL = timedelta(seconds=60)


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class PolicyProfilePort(Protocol):
    async def current_policy_class(
        self,
        household_id: UUID,
        subject_id: UUID | None,
    ) -> ProfileClass: ...

    async def current_policy_class_in_uow(
        self,
        uow: IdentityUnitOfWork,
        household_id: UUID,
        subject_id: UUID | None,
    ) -> ProfileClass: ...


class PolicyEngine:
    def __init__(
        self,
        registry: ActionRegistry,
        profiles: PolicyProfilePort,
        clock: ClockPort,
    ) -> None:
        self._registry = registry
        self._profiles = profiles
        self._clock = clock

    async def decide(self, request: PolicyRequest) -> PolicyDecision:
        rule = self._rule_for_request(request)
        if rule is None:
            return self._decision(PolicyEffect.DENY, "unknown_action", self._registry.version)
        invalid = self._invalid_registered_request(request, rule)
        if invalid is not None:
            return invalid
        profile_class = await self._profiles.current_policy_class(
            request.household_id,
            request.subject_id,
        )
        return self._decide_registered(request, rule, profile_class)

    async def decide_in_uow(
        self,
        uow: IdentityUnitOfWork,
        request: PolicyRequest,
    ) -> PolicyDecision:
        rule = self._rule_for_request(request)
        if rule is None:
            return self._decision(PolicyEffect.DENY, "unknown_action", self._registry.version)
        invalid = self._invalid_registered_request(request, rule)
        if invalid is not None:
            return invalid
        profile_class = await self._profiles.current_policy_class_in_uow(
            uow,
            request.household_id,
            request.subject_id,
        )
        return self._decide_registered(request, rule, profile_class)

    def _rule_for_request(self, request: object) -> ActionRule | None:
        action = getattr(request, "action", None)
        action_name = getattr(action, "action_name", None)
        if type(action_name) is not str:
            return None
        return self._registry.get(action_name)

    def _invalid_registered_request(
        self,
        request: object,
        rule: ActionRule,
    ) -> PolicyDecision | None:
        if type(request) is not PolicyRequest:
            return self._decision(PolicyEffect.DENY, "invalid_policy_request", rule.version)
        action = request.action
        adapter = self._registry.draft_adapter(rule.action_name)
        if adapter is None or type(action) is not adapter:
            return self._decision(PolicyEffect.DENY, "invalid_action_draft", rule.version)
        try:
            validated = adapter.model_validate(action.model_dump(mode="python"))
        except ValidationError:
            return self._decision(PolicyEffect.DENY, "invalid_action_draft", rule.version)
        if validated != action:
            return self._decision(PolicyEffect.DENY, "invalid_action_draft", rule.version)
        try:
            revalidated_request = PolicyRequest.model_validate(
                {field: getattr(request, field) for field in PolicyRequest.model_fields}
            )
        except (AttributeError, TypeError, ValidationError):
            return self._decision(PolicyEffect.DENY, "invalid_policy_request", rule.version)
        if revalidated_request != request:
            return self._decision(PolicyEffect.DENY, "invalid_policy_request", rule.version)
        return None

    def _decide_registered(
        self,
        request: PolicyRequest,
        rule: ActionRule,
        profile_class: ProfileClass,
    ) -> PolicyDecision:
        if profile_class not in rule.allowed_profile_classes:
            if rule.mode == "mutation" and profile_class is ProfileClass.GUEST:
                reason = "guest_mutation_denied"
            elif rule.allowed_profile_classes == frozenset({ProfileClass.OWNER}):
                reason = "owner_profile_required"
            else:
                reason = "profile_class_not_allowed"
            return self._decision(PolicyEffect.DENY, reason, rule.version)
        if rule.mode == "preemptive":
            return self._decision(
                PolicyEffect.ALLOW,
                "preemptive_safety_allow",
                rule.version,
            )
        if rule.mode == "read_only":
            allowed = assurance_satisfies(request.assurance, rule.assurance)
            return self._decision(
                PolicyEffect.ALLOW if allowed else PolicyEffect.DENY,
                "read_only_allow" if allowed else "read_only_denied",
                rule.version,
            )
        if profile_class is ProfileClass.GUEST:
            return self._decision(
                PolicyEffect.DENY,
                "guest_mutation_denied",
                rule.version,
            )
        risk_floor = _RISK_ASSURANCE[effective_risk(rule.risk, request.requested_risk)]
        required = required_assurance_floor(rule.assurance, risk_floor)
        if request.proposal_required_assurance is not None:
            required = required_assurance_floor(
                required,
                request.proposal_required_assurance,
            )
        if not assurance_satisfies(request.assurance, required):
            return self._decision(
                PolicyEffect.STEP_UP,
                "insufficient_assurance",
                rule.version,
                required=required,
            )
        return self._decision(PolicyEffect.ALLOW, "policy_allow", rule.version)

    def _decision(
        self,
        effect: PolicyEffect,
        reason_code: str,
        policy_version: str,
        *,
        required: AssuranceLevel | None = None,
    ) -> PolicyDecision:
        return PolicyDecision(
            effect=effect,
            reason_code=reason_code,
            policy_version=policy_version,
            required_assurance=required,
            expires_at=self._clock.now() + _DECISION_TTL,
        )
