from __future__ import annotations

from datetime import datetime
from typing import Protocol, cast

from pydantic import ValidationError
from tuntun_contracts.actions import ActionBinding, ActionProposalDraft, ValidatedActionProposal
from tuntun_contracts.memory import ProposalContext
from tuntun_core.services.policy.action_registry import ActionRegistry

from .approval_evidence import ValidatedApprovalFacts, approval_rule_digest
from .assurance import proposal_assurance
from .provider_registry import PHASE1_ACTION_PROVIDER_ACTIONS


class ClockPort(Protocol):
    def now(self) -> datetime: ...


class ResourceScopePort(Protocol):
    def build(self, draft: object) -> str: ...


class ActionValidator:
    def __init__(
        self,
        registry: ActionRegistry,
        scopes: ResourceScopePort,
        clock: ClockPort,
    ) -> None:
        self._registry = registry
        self._scopes = scopes
        self._clock = clock

    def validate(self, draft: object, context: object) -> ValidatedActionProposal:
        return self.validate_with_approval_facts(draft, context).validated

    def validate_with_approval_facts(
        self, draft: object, context: object
    ) -> ValidatedApprovalFacts:
        action_name = getattr(draft, "action_name", None)
        if type(action_name) is not str:
            raise PermissionError("unknown_action")
        rule = self._registry.get(action_name)
        if rule is None or getattr(draft, "schema_version", None) != rule.schema_version:
            raise PermissionError("unknown_action")
        if action_name not in PHASE1_ACTION_PROVIDER_ACTIONS:
            raise PermissionError("action_not_proposal")
        if type(context) is not ProposalContext:
            raise PermissionError("invalid_action_context")
        adapter = self._registry.draft_adapter(action_name)
        if adapter is None or type(draft) is not adapter:
            raise PermissionError("invalid_action_draft")
        try:
            validated_draft = cast(
                ActionProposalDraft,
                adapter.model_validate(draft.model_dump(mode="python")),
            )
        except (AttributeError, TypeError, ValidationError) as exc:
            raise PermissionError("invalid_action_draft") from exc
        if validated_draft != draft:
            raise PermissionError("invalid_action_draft")
        if validated_draft.expires_at <= self._clock.now():
            raise PermissionError("expired_action_proposal")
        if validated_draft.uncertainty_micros > rule.maximum_uncertainty_micros:
            raise PermissionError("action_uncertainty_too_high")
        binding = ActionBinding(
            household_id=context.household_id,
            proposal_id=validated_draft.proposal_id,
            turn_id=context.turn_id,
            idempotency_key=validated_draft.idempotency_key,
            action_name=validated_draft.action_name,
            resource_type=validated_draft.resource_type,
            resource_id=validated_draft.resource_id,
            parameter_commitment=validated_draft.parameters_commitment,
            policy_version=rule.version,
            session_id=context.session_id,
            subject_id=context.actor_subject_id,
        )
        validated = ValidatedActionProposal(
            draft=validated_draft,
            binding=binding,
            resource_scope=self._scopes.build(validated_draft),
            required_assurance=proposal_assurance(rule, validated_draft).value,
        )
        return ValidatedApprovalFacts(validated, rule, approval_rule_digest(rule))
