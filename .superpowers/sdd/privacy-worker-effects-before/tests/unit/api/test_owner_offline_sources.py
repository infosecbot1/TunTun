from __future__ import annotations

import importlib
import importlib.util
from dataclasses import FrozenInstanceError, replace
from datetime import UTC, datetime
from typing import Any
from uuid import uuid4

import pytest
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.bootstrap.container import (
    PrivacyPostResponseProductionRuntime,
    ProductionContainer,
)
from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore

MODULE = "tuntun_core.bootstrap.owner_offline_sources"


class Clock:
    def now(self) -> datetime:
        return datetime(2026, 9, 21, tzinfo=UTC)

    def monotonic(self) -> float:
        return 1.0


def boundary() -> OwnerApiBoundaryConfig:
    return OwnerApiBoundaryConfig(
        access_mode="loopback",
        allowed_host="127.0.0.1:8787",
        allowed_origin="http://127.0.0.1:8787",
    )


def sources(**overrides: Any) -> Any:
    assert importlib.util.find_spec(MODULE) is not None, "real owner offline sources required"
    values = {
        "boundary": boundary(),
        "lifecycle": OfflineAsrStatusLifecycle(Clock()),
        "privacy_authority": PrivacyAuthorityStore(uuid4()),
    }
    values.update(overrides)
    return importlib.import_module(MODULE).OwnerOfflineReadSources(**values)


def test_sources_preserve_exact_references_are_frozen_and_redacted() -> None:
    config = boundary()
    lifecycle = OfflineAsrStatusLifecycle(Clock())
    privacy = PrivacyAuthorityStore(uuid4())
    result = sources(boundary=config, lifecycle=lifecycle, privacy_authority=privacy)
    assert result.boundary is config
    assert result.lifecycle is lifecycle
    assert result.privacy_authority is privacy
    assert repr(result) == "OwnerOfflineReadSources()"
    with pytest.raises(FrozenInstanceError):
        result.lifecycle = None


def test_only_privacy_can_be_explicitly_absent() -> None:
    assert sources(privacy_authority=None).privacy_authority is None
    with pytest.raises(TypeError):
        sources(lifecycle=None)
    with pytest.raises(TypeError):
        sources(boundary=None)


@pytest.mark.parametrize("field", ["boundary", "lifecycle", "privacy_authority"])
def test_sources_reject_wrong_concrete_types(field: str) -> None:
    with pytest.raises(TypeError):
        sources(**{field: object()})


def test_sources_reject_subclasses() -> None:
    class AlternateLifecycle(OfflineAsrStatusLifecycle):
        pass

    with pytest.raises(TypeError):
        sources(lifecycle=AlternateLifecycle(Clock()))
    assert replace(sources(), privacy_authority=None).privacy_authority is None


def test_sources_reject_lan_and_tampered_boundaries() -> None:
    lan = OwnerApiBoundaryConfig(
        access_mode="lan_https",
        allowed_host="tuntun.home.arpa:8443",
        allowed_origin="https://tuntun.home.arpa:8443",
    )
    with pytest.raises((TypeError, ValueError)):
        sources(boundary=lan)
    invalid = boundary()
    object.__setattr__(invalid, "allowed_origin", "https://elsewhere.invalid")
    with pytest.raises((TypeError, ValueError)):
        sources(boundary=invalid)


@pytest.mark.parametrize("with_privacy", [False, True])
def test_container_factory_uses_owned_sources_without_observation_or_work(
    monkeypatch: pytest.MonkeyPatch, with_privacy: bool
) -> None:
    # Only the no-I/O factory seam is isolated here. Real construction, startup,
    # successful installation and shutdown are integration requirements.
    container = object.__new__(ProductionContainer)
    lifecycle = OfflineAsrStatusLifecycle(Clock())
    container.offline_asr_lifecycle = lifecycle
    config = boundary()
    privacy = PrivacyAuthorityStore(uuid4()) if with_privacy else None
    runtime = None
    if with_privacy:
        runtime = object.__new__(PrivacyPostResponseProductionRuntime)
        object.__setattr__(runtime, "authority", privacy)
    container.privacy_post_response = runtime

    def forbidden(*args: object, **kwargs: object) -> Any:
        raise AssertionError("source composition must not observe or start work")

    for name in ("snapshot", "bind", "start", "stop"):
        monkeypatch.setattr(OfflineAsrStatusLifecycle, name, forbidden)
    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
    result = container.owner_offline_read_sources(config)
    assert result.boundary is config
    assert result.lifecycle is lifecycle
    assert result.privacy_authority is privacy
    if runtime is not None:
        object.__setattr__(runtime, "authority", object())
        with pytest.raises(TypeError):
            container.owner_offline_read_sources(config)
