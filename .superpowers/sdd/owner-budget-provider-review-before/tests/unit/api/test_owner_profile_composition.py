from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest
from tuntun_core.bootstrap.owner_mutations import build_owner_profile_mutation_runtime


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
        )
