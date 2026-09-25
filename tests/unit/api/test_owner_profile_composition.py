from __future__ import annotations

import inspect
from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime


def test_owner_profile_composition_requires_provider_budget_sources_keyword() -> None:
    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
        "provider_budget_read_sources"
    ]

    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


def test_owner_profile_composition_requires_reachy_access_sources_keyword() -> None:
    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
        "reachy_access_read_sources"
    ]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


def test_owner_profile_composition_requires_offline_sources_keyword() -> None:
    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
        "offline_read_sources"
    ]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


def test_owner_profile_composition_requires_privacy_sources_keyword() -> None:
    parameter = inspect.signature(build_owner_profile_mutation_runtime).parameters[
        "privacy_read_sources"
    ]
    assert parameter.kind is inspect.Parameter.KEYWORD_ONLY
    assert parameter.default is inspect.Parameter.empty


@pytest.mark.parametrize("bad_household", [None, "household", 1])
def test_owner_profile_composition_requires_exact_household(bad_household):
    with pytest.raises(TypeError, match="owner profile composition"):
        build_owner_profile_mutation_runtime(
            household_id=bad_household,
            async_uow_factory=SimpleNamespace(),
            clock=SimpleNamespace(),
            keys=SimpleNamespace(),
            action_memory=SimpleNamespace(),
            authentication=SimpleNamespace(),
            relying_party=SimpleNamespace(),
            provider_budget_read_sources=SimpleNamespace(),
            reachy_access_read_sources=SimpleNamespace(),
            offline_read_sources=SimpleNamespace(),
            privacy_read_sources=SimpleNamespace(),
        )


def test_owner_profile_composition_rejects_incomplete_runtime():
    with pytest.raises(TypeError, match="owner profile composition"):
        build_owner_profile_mutation_runtime(
            household_id=uuid4(),
            async_uow_factory=SimpleNamespace(),
            clock=SimpleNamespace(),
            keys=SimpleNamespace(),
            action_memory=SimpleNamespace(),
            authentication=SimpleNamespace(),
            relying_party=SimpleNamespace(),
            provider_budget_read_sources=SimpleNamespace(),
            reachy_access_read_sources=SimpleNamespace(),
            offline_read_sources=SimpleNamespace(),
            privacy_read_sources=SimpleNamespace(),
        )
