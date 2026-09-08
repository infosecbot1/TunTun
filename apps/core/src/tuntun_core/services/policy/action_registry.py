from __future__ import annotations

import os
from collections.abc import Mapping
from dataclasses import dataclass
from importlib.resources import files
from pathlib import Path
from types import MappingProxyType
from typing import Literal, cast, get_args

import yaml
from pydantic import BaseModel
from tuntun_contracts.actions import ACTION_RESOURCE_TYPE_BY_NAME, ActionProposalDraft
from tuntun_contracts.policy import AssuranceLevel, RiskTier
from tuntun_core.domain.profile import ProfileClass

ActionMode = Literal["mutation", "preemptive", "read_only"]
DraftModel = type[BaseModel]
_ALLOWED_RULE_FIELDS = frozenset({"risk", "assurance", "mode", "allowed_profiles"})
_ALLOWED_TOP_LEVEL_FIELDS = frozenset({"version", "actions"})
_VALID_MODES = frozenset({"mutation", "preemptive", "read_only"})
_PREEMPTIVE_ACTIONS = frozenset({"privacy.on", "mute", "stop"})
_READ_ONLY_ACTIONS = frozenset({"timer.status", "system.status", "reachy.status"})


@dataclass(frozen=True, slots=True)
class ActionRule:
    action_name: str
    risk: RiskTier
    assurance: AssuranceLevel
    version: str
    allowed_profile_classes: frozenset[ProfileClass]
    mode: ActionMode = "mutation"
    schema_version: Literal["1.0"] = "1.0"
    maximum_uncertainty_micros: int = 200_000


def _closed_draft_adapters() -> Mapping[str, DraftModel]:
    annotated_union = get_args(ActionProposalDraft)[0]
    result: dict[str, DraftModel] = {}
    for candidate in get_args(annotated_union):
        if not isinstance(candidate, type) or not issubclass(candidate, BaseModel):
            raise RuntimeError("action proposal union contains a non-model member")
        action_names = get_args(candidate.model_fields["action_name"].annotation)
        if not action_names:
            raise RuntimeError("action proposal model has no literal action names")
        for action_name in action_names:
            if type(action_name) is not str or action_name in result:
                raise RuntimeError("action proposal model mapping is not closed and unique")
            result[action_name] = candidate
    if frozenset(result) != frozenset(ACTION_RESOURCE_TYPE_BY_NAME):
        raise RuntimeError("action resource and draft registries differ")
    return MappingProxyType(result)


_DRAFT_ADAPTERS = _closed_draft_adapters()


class ActionRegistry:
    def __init__(
        self,
        document: Mapping[str, object],
        draft_adapters: Mapping[str, DraftModel] | None = None,
    ) -> None:
        if set(document) != _ALLOWED_TOP_LEVEL_FIELDS:
            raise ValueError("policy document fields are not exact")
        version = document.get("version")
        raw_actions = document.get("actions")
        if type(version) is not str or not 1 <= len(version) <= 128:
            raise ValueError("policy version is invalid")
        if not isinstance(raw_actions, Mapping):
            raise ValueError("policy actions must be a mapping")
        adapters = dict(_DRAFT_ADAPTERS if draft_adapters is None else draft_adapters)
        expected_names = frozenset(ACTION_RESOURCE_TYPE_BY_NAME)
        if frozenset(adapters) != expected_names or frozenset(raw_actions) != expected_names:
            raise ValueError("policy rules and closed draft adapters must have exact coverage")
        rules: dict[str, ActionRule] = {}
        for action_name, raw_rule in raw_actions.items():
            if type(action_name) is not str or not isinstance(raw_rule, Mapping):
                raise ValueError("policy action rule is invalid")
            if not set(raw_rule) <= _ALLOWED_RULE_FIELDS:
                raise ValueError("policy action rule fields are not closed")
            if not {"risk", "assurance", "allowed_profiles"} <= set(raw_rule):
                raise ValueError("policy action rule is incomplete")
            mode_value = raw_rule.get("mode", "mutation")
            if type(mode_value) is not str or mode_value not in _VALID_MODES:
                raise ValueError("policy action mode is invalid")
            expected_mode: ActionMode = (
                "preemptive"
                if action_name in _PREEMPTIVE_ACTIONS
                else "read_only"
                if action_name in _READ_ONLY_ACTIONS
                else "mutation"
            )
            if mode_value != expected_mode:
                raise ValueError("policy action mode disagrees with the closed action partition")
            raw_profiles = raw_rule["allowed_profiles"]
            if not isinstance(raw_profiles, list) or not raw_profiles:
                raise ValueError("action rule requires allowed profiles")
            try:
                profiles = frozenset(ProfileClass(value) for value in raw_profiles)
                risk = RiskTier(raw_rule["risk"])
                assurance = AssuranceLevel(raw_rule["assurance"])
            except (TypeError, ValueError) as exc:
                raise ValueError("policy action rule contains an invalid enum") from exc
            if len(profiles) != len(raw_profiles):
                raise ValueError("policy action rule repeats an allowed profile")
            if (
                expected_mode in {"preemptive", "read_only"}
                and assurance is not AssuranceLevel.GUEST
            ):
                raise ValueError("non-mutating actions cannot request step-up")
            rules[action_name] = ActionRule(
                action_name=action_name,
                risk=risk,
                assurance=assurance,
                version=version,
                allowed_profile_classes=profiles,
                mode=expected_mode,
            )
        self.version = version
        self._rules = MappingProxyType(rules)
        self._draft_adapters = MappingProxyType(adapters)

    @classmethod
    def from_text(cls, source: str) -> ActionRegistry:
        try:
            document = yaml.safe_load(source)
        except yaml.YAMLError as exc:
            raise ValueError("policy document could not be loaded") from exc
        if not isinstance(document, Mapping):
            raise ValueError("policy document must be a mapping")
        return cls(cast(Mapping[str, object], document))

    @classmethod
    def from_path(cls, path: Path) -> ActionRegistry:
        try:
            source = path.read_text(encoding="utf-8")
        except (OSError, UnicodeError) as exc:
            raise ValueError("policy document could not be loaded") from exc
        return cls.from_text(source)

    @classmethod
    def default(cls) -> ActionRegistry:
        packaged = files("tuntun_core").joinpath("_policy_assets/default.yaml")
        try:
            return cls.from_text(packaged.read_text(encoding="utf-8"))
        except FileNotFoundError:
            pass
        scenario_root = os.environ.get("TUNTUN_SCENARIO_ROOT_PATH")
        if scenario_root:
            scenario_path = Path(scenario_root) / "config" / "policies" / "default.yaml"
            if scenario_path.is_file():
                return cls.from_path(scenario_path)
        repository_root = Path(__file__).resolve().parents[6]
        return cls.from_path(repository_root / "config" / "policies" / "default.yaml")

    def get(self, action_name: str) -> ActionRule | None:
        return self._rules.get(action_name)

    def draft_adapter(self, action_name: str) -> DraftModel | None:
        return self._draft_adapters.get(action_name)

    def names(self) -> frozenset[str]:
        return frozenset(self._rules)
