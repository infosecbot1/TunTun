from __future__ import annotations

import importlib
import importlib.util
from dataclasses import FrozenInstanceError, replace
from typing import Any
from uuid import uuid4

import pytest
from tuntun_core.adapters.reachy.current_session import (
    CoreDisconnectSafetyFacade,
    CurrentReachySessionChannel,
)
from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.bootstrap.container import (
    PrivacyPostResponseProductionRuntime,
    ProductionContainer,
)
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore

MODULE = "tuntun_core.bootstrap.owner_reachy_access_sources"


def boundary() -> OwnerApiBoundaryConfig:
    return OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )


def channel() -> CurrentReachySessionChannel:
    async def cancel(turn: object, reason: str) -> None:
        raise AssertionError("status read must not cancel a turn")

    return CurrentReachySessionChannel(
        safety=CoreDisconnectSafetyFacade(active_turn_id=lambda: None, cancel_turn=cancel)
    )


def sources(**overrides: Any) -> Any:
    assert importlib.util.find_spec(MODULE) is not None, "real owner Reachy/access sources required"
    values = {
        "boundary": boundary(),
        "supervisor": ReachyTransportSupervisorState(),
        "current_session": channel(),
        "privacy_authority": PrivacyAuthorityStore(uuid4()),
    }
    values.update(overrides)
    return importlib.import_module(MODULE).OwnerReachyAccessReadSources(**values)


def test_sources_preserve_exact_references_are_frozen_and_redacted() -> None:
    config, supervisor, session, privacy = (
        boundary(),
        ReachyTransportSupervisorState(),
        channel(),
        PrivacyAuthorityStore(uuid4()),
    )
    result = sources(
        boundary=config, supervisor=supervisor, current_session=session, privacy_authority=privacy
    )
    assert result.boundary is config
    assert result.supervisor is supervisor
    assert result.current_session is session
    assert result.privacy_authority is privacy
    assert repr(result) == "OwnerReachyAccessReadSources()"
    with pytest.raises(FrozenInstanceError):
        result.supervisor = None


def test_sources_allow_explicit_absence_only() -> None:
    result = sources(supervisor=None, current_session=None, privacy_authority=None)
    assert result.supervisor is result.current_session is result.privacy_authority is None


@pytest.mark.parametrize(
    "field", ["boundary", "supervisor", "current_session", "privacy_authority"]
)
def test_sources_reject_wrong_concrete_types(field: str) -> None:
    with pytest.raises(TypeError):
        sources(**{field: object()})


@pytest.mark.parametrize("field", ["supervisor", "current_session"])
def test_sources_reject_partial_transport(field: str) -> None:
    with pytest.raises(TypeError):
        sources(**{field: None})


def test_sources_reject_lan_boundary() -> None:
    lan = OwnerApiBoundaryConfig(
        access_mode="lan_https",
        allowed_host="tuntun.home.arpa:8443",
        allowed_origin="https://tuntun.home.arpa:8443",
    )
    with pytest.raises((TypeError, ValueError)):
        sources(boundary=lan)


def test_sources_reject_subclasses() -> None:
    class AlternateSupervisor(ReachyTransportSupervisorState):
        pass

    with pytest.raises(TypeError):
        sources(supervisor=AlternateSupervisor())
    result = sources()
    assert replace(result, privacy_authority=None).privacy_authority is None


def test_container_source_factory_preserves_owned_privacy_without_observation(
    monkeypatch: Any,
) -> None:
    # Only the no-I/O factory seam is under test; real construction is covered
    # separately by test_production_container_builds_one_shared_core_transport_composition.
    container = object.__new__(ProductionContainer)
    src = sources()
    container.reachy_transport_supervisor = src.supervisor
    container.current_reachy_session = src.current_session
    runtime = object.__new__(PrivacyPostResponseProductionRuntime)
    object.__setattr__(runtime, "authority", src.privacy_authority)
    container.privacy_post_response = runtime

    def forbidden(self: Any) -> Any:
        raise AssertionError("source composition must not observe state")

    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
    monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(forbidden))
    result = container.owner_reachy_access_read_sources(src.boundary)
    assert result.boundary is src.boundary
    assert result.supervisor is src.supervisor
    assert result.current_session is src.current_session
    assert result.privacy_authority is src.privacy_authority
    object.__setattr__(runtime, "authority", object())
    with pytest.raises(TypeError):
        container.owner_reachy_access_read_sources(src.boundary)
