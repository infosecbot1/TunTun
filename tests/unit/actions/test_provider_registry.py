from __future__ import annotations

from dataclasses import dataclass

import pytest
from tuntun_contracts.actions import ACTION_RESOURCE_TYPE_BY_NAME
from tuntun_core.services.actions.provider_registry import (
    PHASE1_ACTION_PROVIDER_ACTIONS,
    PHASE1_DATABASE_LOCAL_ACTIONS,
    PHASE1_EXTERNAL_POST_COMMIT_ACTIONS,
    PHASE1_NON_PROPOSAL_ACTIONS,
    ActionProviderRegistry,
)


@dataclass(frozen=True, slots=True)
class _LocalProvider:
    provider_name: str
    action_names: frozenset[str]

    async def execute_in_uow(self, uow, proposal, auth):
        raise AssertionError("not called")


@dataclass(frozen=True, slots=True)
class _ExternalProvider:
    provider_name: str
    action_names: frozenset[str]

    async def execute(self, proposal, auth):
        raise AssertionError("not called")


def test_phase1_effect_partition_is_closed_and_disjoint() -> None:
    assert PHASE1_DATABASE_LOCAL_ACTIONS.isdisjoint(PHASE1_EXTERNAL_POST_COMMIT_ACTIONS)
    assert PHASE1_DATABASE_LOCAL_ACTIONS | PHASE1_EXTERNAL_POST_COMMIT_ACTIONS == (
        PHASE1_ACTION_PROVIDER_ACTIONS
    )
    assert PHASE1_NON_PROPOSAL_ACTIONS.isdisjoint(PHASE1_ACTION_PROVIDER_ACTIONS)
    assert frozenset(ACTION_RESOURCE_TYPE_BY_NAME) == (
        PHASE1_NON_PROPOSAL_ACTIONS | PHASE1_ACTION_PROVIDER_ACTIONS
    )
    assert {
        "memory.export",
        "profile.delete",
        "profile.export",
        "backup.restore",
        "access.change",
    } <= PHASE1_EXTERNAL_POST_COMMIT_ACTIONS


def test_registry_rejects_wrong_effect_partition_before_registration() -> None:
    registry = ActionProviderRegistry()

    with pytest.raises(ValueError, match="effect partition"):
        registry.register_local(_LocalProvider("wrong-local", frozenset({"backup.restore"})))
    with pytest.raises(ValueError, match="effect partition"):
        registry.register_external(
            _ExternalProvider("wrong-external", frozenset({"timer.create"})),
            replay_policy="deny",
        )

    assert registry.action_names() == frozenset()


def test_registry_rejects_duplicate_registration_atomically() -> None:
    registry = ActionProviderRegistry()
    registry.register_local(_LocalProvider("timer", frozenset({"timer.create"})))

    with pytest.raises(ValueError, match="duplicate"):
        registry.register_local(
            _LocalProvider("mixed", frozenset({"timer.create", "timer.cancel"}))
        )

    assert registry.action_names() == frozenset({"timer.create"})


def test_registry_fails_closed_for_unknown_or_unregistered_action() -> None:
    registry = ActionProviderRegistry()

    with pytest.raises(PermissionError, match="action_provider_not_registered"):
        registry.get("unknown.action")
    with pytest.raises(PermissionError, match="action_provider_not_registered"):
        registry.get("timer.create")


def test_phase1_completion_requires_exact_policy_and_provider_coverage() -> None:
    registry = ActionProviderRegistry()
    registry.register_local(_LocalProvider("local", PHASE1_DATABASE_LOCAL_ACTIONS))
    registry.register_external(
        _ExternalProvider("external", PHASE1_EXTERNAL_POST_COMMIT_ACTIONS),
        replay_policy="deny",
    )

    registry.require_phase1_complete(frozenset(ACTION_RESOURCE_TYPE_BY_NAME))

    assert registry.local_action_names() == PHASE1_DATABASE_LOCAL_ACTIONS
    assert registry.external_action_names() == PHASE1_EXTERNAL_POST_COMMIT_ACTIONS
    assert registry.sealed is True
    with pytest.raises(RuntimeError, match="sealed"):
        registry.register_local(_LocalProvider("late", frozenset({"timer.cancel"})))


@pytest.mark.parametrize(
    "policy_names",
    (
        frozenset(ACTION_RESOURCE_TYPE_BY_NAME) - {"stop"},
        frozenset(ACTION_RESOURCE_TYPE_BY_NAME) | {"unknown.action"},
    ),
)
def test_phase1_completion_rejects_policy_drift(policy_names: frozenset[str]) -> None:
    registry = ActionProviderRegistry()
    registry.register_local(_LocalProvider("local", PHASE1_DATABASE_LOCAL_ACTIONS))
    registry.register_external(
        _ExternalProvider("external", PHASE1_EXTERNAL_POST_COMMIT_ACTIONS),
        replay_policy="idempotent_resume",
    )

    with pytest.raises(RuntimeError, match="policy_and_provider_action_sets_differ"):
        registry.require_phase1_complete(policy_names)

    assert registry.sealed is False


def test_registration_requires_async_effect_method_and_canonical_metadata() -> None:
    class _SyncLocal:
        provider_name = "sync"
        action_names = frozenset({"timer.create"})

        def execute_in_uow(self, uow, proposal, auth):
            return None

    registry = ActionProviderRegistry()
    with pytest.raises(TypeError, match="async execute_in_uow"):
        registry.register_local(_SyncLocal())
    with pytest.raises(ValueError, match="provider name"):
        registry.register_local(_LocalProvider("Not Canonical", frozenset({"timer.create"})))
