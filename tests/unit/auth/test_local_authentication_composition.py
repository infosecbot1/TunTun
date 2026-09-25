from __future__ import annotations

from datetime import datetime
from typing import cast

import pytest
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.services.auth.local import LocalAuthenticationService

from tests.identity_support import (
    build_test_local_authentication,
    task1_test_identity_keys,
)


class _UnopenedFactory:
    def __call__(self):
        raise AssertionError("authentication construction allocated an original")


class _UnreadClock:
    def now(self) -> datetime:
        raise AssertionError("authentication construction read the clock")


def test_narrow_auth_composition_preserves_factory_without_allocation():
    first_factory = cast(AsyncUnitOfWorkFactory, _UnopenedFactory())
    second_factory = cast(AsyncUnitOfWorkFactory, _UnopenedFactory())
    clock = _UnreadClock()
    keys = task1_test_identity_keys()

    first = build_test_local_authentication(first_factory, clock, keys)
    second = build_test_local_authentication(second_factory, clock, keys)

    assert type(first) is type(second) is LocalAuthenticationService
    first.require_uow_factory(first_factory)
    second.require_uow_factory(second_factory)
    with pytest.raises(TypeError, match="owner_lockout_authentication_factory_mismatch"):
        first.require_uow_factory(second_factory)
    with pytest.raises(TypeError, match="owner_lockout_authentication_factory_mismatch"):
        second.require_uow_factory(first_factory)
