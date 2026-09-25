from __future__ import annotations

from pydantic import ValidationError
from tuntun_contracts.actions import ValidatedActionProposal
from tuntun_contracts.policy import AssuranceLevel, AuthContext, PolicyRequest
from tuntun_core.services.policy.action_registry import ActionRegistry
from tuntun_core.services.policy.assurance import assurance_satisfies

from .parameter_binding import ActionBindingVerifier


class ActionPolicyRequestFactory:
    def __init__(
        self,
        registry: ActionRegistry,
        binding_verifier: ActionBindingVerifier,
    ) -> None:
        self._registry = registry
        self._bindings = binding_verifier

    def build(
        self,
        proposal: ValidatedActionProposal,
        auth: AuthContext,
    ) -> PolicyRequest:
        if type(proposal) is not ValidatedActionProposal or type(auth) is not AuthContext:
            raise PermissionError("validated_action_and_auth_required")
        try:
            revalidated = ValidatedActionProposal.model_validate(proposal.model_dump(mode="python"))
        except ValidationError as exc:
            raise PermissionError("invalid_validated_action_proposal") from exc
        if revalidated != proposal:
            raise PermissionError("invalid_validated_action_proposal")
        try:
            revalidated_auth = AuthContext.model_validate(auth.model_dump(mode="python"))
        except ValidationError as exc:
            raise PermissionError("invalid_auth_context") from exc
        if revalidated_auth != auth:
            raise PermissionError("invalid_auth_context")
        self._bindings.require_exact(proposal.binding, revalidated_auth.binding)
        rule = self._registry.get(proposal.draft.action_name)
        if rule is None:
            raise PermissionError("unknown_action")
        if proposal.binding.policy_version != rule.version:
            raise PermissionError("policy_version_changed")
        try:
            proposal_floor = AssuranceLevel(proposal.required_assurance)
        except (TypeError, ValueError) as exc:
            raise PermissionError("invalid_proposal_required_assurance") from exc
        if not assurance_satisfies(proposal_floor, rule.assurance):
            raise PermissionError("proposal_required_assurance_below_registry_floor")
        return PolicyRequest(
            household_id=proposal.binding.household_id,
            subject_id=revalidated_auth.subject_id,
            action=proposal.draft,
            requested_risk=rule.risk,
            assurance=revalidated_auth.assurance,
            proposal_required_assurance=proposal_floor,
        )
