from __future__ import annotations

import inspect
import re
from dataclasses import dataclass
from typing import Literal

from tuntun_contracts.actions import ACTION_RESOURCE_TYPE_BY_NAME

PHASE1_DATABASE_LOCAL_ACTIONS = frozenset(
    {
        "timer.create",
        "timer.cancel",
        "profile.create",
        "profile.edit",
        "profile.revoke",
        "consent.grant",
        "consent.revoke",
        "identity.enroll",
        "identity.enrollment.cancel",
        "memory.propose",
        "memory.approve",
        "memory.edit_approve",
        "memory.reject",
        "memory.expire",
        "memory.delete",
        "search.profile_mode.change",
        "search.experimental.activate",
    }
)

PHASE1_NON_PROPOSAL_ACTIONS = frozenset(
    {"privacy.on", "mute", "stop", "timer.status", "system.status", "reachy.status"}
)

PHASE1_EXTERNAL_POST_COMMIT_ACTIONS = frozenset(
    {
        "privacy.off",
        "mute.off",
        "reachy.gesture_test",
        "offline.prompt_test",
        "memory.export",
        "profile.delete",
        "profile.export",
        "provider.review",
        "provider.configure",
        "budget.change",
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

PHASE1_ACTION_PROVIDER_ACTIONS = PHASE1_DATABASE_LOCAL_ACTIONS | PHASE1_EXTERNAL_POST_COMMIT_ACTIONS

_CONTRACT_ACTIONS = frozenset(ACTION_RESOURCE_TYPE_BY_NAME)
if (
    PHASE1_DATABASE_LOCAL_ACTIONS & PHASE1_EXTERNAL_POST_COMMIT_ACTIONS
    or PHASE1_NON_PROPOSAL_ACTIONS & PHASE1_ACTION_PROVIDER_ACTIONS
    or PHASE1_NON_PROPOSAL_ACTIONS | PHASE1_ACTION_PROVIDER_ACTIONS != _CONTRACT_ACTIONS
):
    raise RuntimeError("Phase 1 action effect partition differs from the contract registry")

EffectKind = Literal["database_local", "external_post_commit"]
ReplayPolicy = Literal["not_applicable", "deny", "idempotent_resume"]
_PROVIDER_NAME = re.compile(r"^[a-z][a-z0-9_.-]{0,63}$", re.ASCII)


@dataclass(frozen=True, slots=True)
class ActionProviderRegistration:
    action_name: str
    effect_kind: EffectKind
    replay_policy: ReplayPolicy
    provider_name: str
    provider: object


class ActionProviderRegistry:
    def __init__(self) -> None:
        self._registrations: dict[str, ActionProviderRegistration] = {}
        self._provider_names: set[str] = set()
        self._sealed = False

    @property
    def sealed(self) -> bool:
        return self._sealed

    def register_local(self, provider: object) -> None:
        self._register(
            provider,
            effect_kind="database_local",
            replay_policy="not_applicable",
            required_method="execute_in_uow",
        )

    def register_external(
        self,
        provider: object,
        *,
        replay_policy: Literal["deny", "idempotent_resume"],
    ) -> None:
        if replay_policy not in {"deny", "idempotent_resume"}:
            raise ValueError("external action replay policy is invalid")
        self._register(
            provider,
            effect_kind="external_post_commit",
            replay_policy=replay_policy,
            required_method="execute",
        )

    def _register(
        self,
        provider: object,
        *,
        effect_kind: EffectKind,
        replay_policy: ReplayPolicy,
        required_method: str,
    ) -> None:
        if self._sealed:
            raise RuntimeError("action provider registry is sealed")
        provider_name = getattr(provider, "provider_name", None)
        if type(provider_name) is not str or _PROVIDER_NAME.fullmatch(provider_name) is None:
            raise ValueError("canonical action provider name required")
        action_names = getattr(provider, "action_names", None)
        if type(action_names) is not frozenset or not action_names:
            raise ValueError("action provider must declare an immutable non-empty action set")
        if any(type(name) is not str for name in action_names):
            raise ValueError("action provider action names must be text")
        expected_partition = (
            PHASE1_DATABASE_LOCAL_ACTIONS
            if effect_kind == "database_local"
            else PHASE1_EXTERNAL_POST_COMMIT_ACTIONS
        )
        if not action_names <= expected_partition:
            raise ValueError("action provider disagrees with the Phase 1 effect partition")
        duplicate_actions = action_names & self._registrations.keys()
        if duplicate_actions or provider_name in self._provider_names:
            raise ValueError("duplicate action provider registration")
        method = getattr(provider, required_method, None)
        if not callable(method) or not inspect.iscoroutinefunction(method):
            raise TypeError(f"action provider requires async {required_method}")
        additions = {
            action_name: ActionProviderRegistration(
                action_name=action_name,
                effect_kind=effect_kind,
                replay_policy=replay_policy,
                provider_name=provider_name,
                provider=provider,
            )
            for action_name in action_names
        }
        self._registrations.update(additions)
        self._provider_names.add(provider_name)

    def get(self, action_name: str) -> ActionProviderRegistration:
        if type(action_name) is not str:
            raise PermissionError("action_provider_not_registered")
        registration = self._registrations.get(action_name)
        if registration is None:
            raise PermissionError("action_provider_not_registered")
        return registration

    def local_action_names(self) -> frozenset[str]:
        return frozenset(
            name
            for name, registration in self._registrations.items()
            if registration.effect_kind == "database_local"
        )

    def external_action_names(self) -> frozenset[str]:
        return frozenset(
            name
            for name, registration in self._registrations.items()
            if registration.effect_kind == "external_post_commit"
        )

    def action_names(self) -> frozenset[str]:
        return frozenset(self._registrations)

    def require_phase1_complete(self, policy_action_names: frozenset[str]) -> None:
        if type(policy_action_names) is not frozenset or policy_action_names != _CONTRACT_ACTIONS:
            raise RuntimeError("policy_and_provider_action_sets_differ")
        if self.local_action_names() != PHASE1_DATABASE_LOCAL_ACTIONS:
            raise RuntimeError("phase1_database_local_provider_registry_incomplete")
        if self.external_action_names() != PHASE1_EXTERNAL_POST_COMMIT_ACTIONS:
            raise RuntimeError("phase1_external_provider_registry_incomplete")
        self._sealed = True
