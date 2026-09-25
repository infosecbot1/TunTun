from __future__ import annotations

from datetime import datetime
from types import SimpleNamespace
from typing import cast

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.bootstrap import action_memory
from tuntun_core.services.auth.local import LocalAuthenticationService
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.identity.runtime import Task1IdentityMutationServices
from tuntun_core.services.transactions.mutation_scope import AtomicMutationScope

from tests.identity_support import task1_test_identity_keys


class _UnopenedFactory:
    def __init__(self):
        self.registrations = []

    def __call__(self):
        raise AssertionError("composition allocated an original")

    def register_repository_facades(self, facades):
        self.registrations.append(dict(facades))


class _UnreadClock:
    def now(self) -> datetime:
        raise AssertionError("composition read the clock")

    def monotonic(self) -> float:
        raise AssertionError("composition read the clock")


def test_action_evidence_composes_real_services_without_original_or_clock_read():
    recorder = _UnopenedFactory()
    factory = cast(AsyncUnitOfWorkFactory, recorder)
    keys, clock = task1_test_identity_keys(), _UnreadClock()
    auth_builder = getattr(action_memory, "build_sqlcipher_action_evidence_authentication", None)
    assert auth_builder is not None, "real action-evidence authentication builder required"
    auth = auth_builder(factory, clock, keys)
    assert type(auth) is LocalAuthenticationService
    assert recorder.registrations == []
    auth.require_uow_factory(factory)
    runtime = action_memory.build_sqlcipher_action_evidence_runtime(
        factory,
        clock,
        keys,
        authentication=auth,
        budget_evidence=BudgetEvidenceService(keys.receipt.root_key, keys.receipt.key_id, clock),
    )
    assert type(runtime) is action_memory.ActionEvidenceRuntime
    assert runtime.authentication is auth
    assert [tuple(item) for item in recorder.registrations] == [
        ("action_proposals",),
        ("action_receipts",),
        ("action_execution_claims",),
    ]
    assert not hasattr(runtime, "action_provider_registry")
    assert not hasattr(runtime, "action_mutations")
    assert not hasattr(runtime, "memory_proposals")


def test_action_evidence_rejects_auth_for_another_factory_before_registration():
    first, second = _UnopenedFactory(), _UnopenedFactory()
    keys, clock = task1_test_identity_keys(), _UnreadClock()
    auth_builder = getattr(action_memory, "build_sqlcipher_action_evidence_authentication", None)
    assert auth_builder is not None, "real action-evidence authentication builder required"
    auth = auth_builder(cast(AsyncUnitOfWorkFactory, first), clock, keys)
    with pytest.raises(TypeError, match="^owner_lockout_authentication_factory_mismatch$"):
        action_memory.build_sqlcipher_action_evidence_runtime(
            cast(AsyncUnitOfWorkFactory, second),
            clock,
            keys,
            authentication=auth,
            budget_evidence=BudgetEvidenceService(
                keys.receipt.root_key, keys.receipt.key_id, clock
            ),
        )
    assert first.registrations == second.registrations == []


def test_general_action_memory_still_requires_installation_owned_scope_first():
    recorder = _UnopenedFactory()
    factory = cast(AsyncUnitOfWorkFactory, recorder)
    keys, clock = task1_test_identity_keys(), _UnreadClock()
    services = cast(
        Task1IdentityMutationServices,
        SimpleNamespace(
            enrollment_mutations=SimpleNamespace(mutation_scope=AtomicMutationScope(factory))
        ),
    )
    with pytest.raises(TypeError, match="^action_memory_installation_mutation_scope_required$"):
        action_memory.build_sqlcipher_action_memory_runtime(
            factory,
            clock,
            keys,
            identity_services=services,
            budget_evidence=BudgetEvidenceService(
                keys.receipt.root_key, keys.receipt.key_id, clock
            ),
        )
    assert recorder.registrations == []
