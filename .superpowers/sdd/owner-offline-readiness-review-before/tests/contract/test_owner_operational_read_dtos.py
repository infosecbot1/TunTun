from __future__ import annotations

import hashlib
import json
from datetime import UTC, datetime, timedelta, timezone
from typing import Any

import pytest
from pydantic import ValidationError
from tuntun_core.api.operational_dtos import AccessConfigView, ReachyView

_OBSERVED_AT = datetime(2026, 9, 21, 4, 30, tzinfo=UTC)
_STATES = (
    "not_configured",
    "ready",
    "privacy_blocked",
    "unavailable",
    "degraded",
)


def _reachy_payload(**overrides: object) -> dict[str, object]:
    from tuntun_core.api.operational_dtos import REACHY_GESTURE_TEST_REGISTRY

    payload: dict[str, object] = {
        "state": "ready",
        "transport_configured": True,
        "transport_ready": True,
        "authenticated_session_available": True,
        "privacy_closed": False,
        "gesture_tests": REACHY_GESTURE_TEST_REGISTRY,
        "observed_at": _OBSERVED_AT,
    }
    payload.update(overrides)
    return payload


@pytest.mark.parametrize(
    (
        "state",
        "transport_configured",
        "transport_ready",
        "authenticated_session_available",
        "privacy_closed",
    ),
    (
        ("not_configured", False, None, None, None),
        ("not_configured", False, None, None, False),
        ("not_configured", False, None, None, True),
        ("degraded", True, False, None, None),
        ("degraded", True, False, False, True),
        ("degraded", True, False, True, False),
        ("unavailable", True, None, None, None),
        ("unavailable", True, None, True, True),
        ("unavailable", True, True, False, False),
        ("unavailable", True, True, None, True),
        ("unavailable", True, True, True, None),
        ("privacy_blocked", True, True, True, True),
        ("ready", True, True, True, False),
    ),
)
def test_reachy_status_accepts_every_meaningful_first_matching_state_row(
    state: str,
    transport_configured: bool,
    transport_ready: bool | None,
    authenticated_session_available: bool | None,
    privacy_closed: bool | None,
) -> None:
    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView

    view = OwnerReachyStatusView.model_validate(
        _reachy_payload(
            state=state,
            transport_configured=transport_configured,
            transport_ready=transport_ready,
            authenticated_session_available=authenticated_session_available,
            privacy_closed=privacy_closed,
        )
    )

    assert view.state == state
    assert view.transport_ready is transport_ready
    assert view.authenticated_session_available is authenticated_session_available
    assert view.privacy_closed is privacy_closed
    assert view.observed_at == _OBSERVED_AT


@pytest.mark.parametrize(
    (
        "expected_state",
        "transport_configured",
        "transport_ready",
        "authenticated_session_available",
        "privacy_closed",
    ),
    (
        ("not_configured", False, None, None, True),
        ("degraded", True, False, True, True),
        ("unavailable", True, None, True, False),
        ("unavailable", True, True, False, True),
        ("unavailable", True, True, True, None),
        ("privacy_blocked", True, True, True, True),
        ("ready", True, True, True, False),
    ),
)
def test_reachy_status_rejects_every_illegal_state_for_observed_facts(
    expected_state: str,
    transport_configured: bool,
    transport_ready: bool | None,
    authenticated_session_available: bool | None,
    privacy_closed: bool | None,
) -> None:
    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView

    for wrong_state in set(_STATES) - {expected_state}:
        with pytest.raises(ValidationError, match="inconsistent"):
            OwnerReachyStatusView.model_validate(
                _reachy_payload(
                    state=wrong_state,
                    transport_configured=transport_configured,
                    transport_ready=transport_ready,
                    authenticated_session_available=authenticated_session_available,
                    privacy_closed=privacy_closed,
                )
            )


@pytest.mark.parametrize(
    ("transport_ready", "authenticated_session_available"),
    ((False, None), (True, None), (None, False), (None, True)),
)
def test_unconfigured_reachy_transport_rejects_transport_or_session_facts(
    transport_ready: bool | None,
    authenticated_session_available: bool | None,
) -> None:
    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView

    with pytest.raises(ValidationError, match="unconfigured transport facts"):
        OwnerReachyStatusView.model_validate(
            _reachy_payload(
                state="not_configured",
                transport_configured=False,
                transport_ready=transport_ready,
                authenticated_session_available=authenticated_session_available,
            )
        )


def test_reachy_status_requires_exact_fields_strict_booleans_and_gesture_registry() -> None:
    from tuntun_core.api.operational_read_dtos import OwnerReachyStatusView

    required_nullable = (
        "transport_ready",
        "authenticated_session_available",
        "privacy_closed",
    )
    for field_name in required_nullable:
        payload = _reachy_payload()
        del payload[field_name]
        with pytest.raises(ValidationError, match=field_name):
            OwnerReachyStatusView.model_validate(payload)

    for field_name in (
        "transport_configured",
        "transport_ready",
        "authenticated_session_available",
        "privacy_closed",
    ):
        for non_bool in (0, 1, "false", "true"):
            with pytest.raises(ValidationError, match=field_name):
                OwnerReachyStatusView.model_validate(_reachy_payload(**{field_name: non_bool}))

    invalid_registries: tuple[object, ...] = (
        (),
        ({"gesture": "nod", "display_text": "Wrong label."},),
        ({"gesture": "nod", "display_text": "Nod once."},) * 2,
        ({"gesture": "wave", "display_text": "Nod once."},),
    )
    for gesture_tests in invalid_registries:
        with pytest.raises(ValidationError):
            OwnerReachyStatusView.model_validate(_reachy_payload(gesture_tests=gesture_tests))

    for legacy_field in ("ready", "privacy_blocked", "updated_at"):
        with pytest.raises(ValidationError, match=legacy_field):
            OwnerReachyStatusView.model_validate(_reachy_payload(**{legacy_field: False}))


@pytest.mark.parametrize(
    "timestamp",
    (
        datetime(2026, 9, 21, 4, 30),
        datetime(2026, 9, 21, 12, 30, tzinfo=timezone(timedelta(hours=8))),
    ),
)
def test_operational_read_models_reject_non_utc_datetime_objects(timestamp: datetime) -> None:
    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView

    with pytest.raises(ValidationError, match="UTC|timezone-aware"):
        OwnerReachyStatusView.model_validate(_reachy_payload(observed_at=timestamp))
    with pytest.raises(ValidationError, match="UTC|timezone-aware"):
        OwnerAccessStatusView(
            access_mode="loopback",
            lan_https=None,
            observed_at=timestamp,
        )


@pytest.mark.parametrize(
    "timestamp",
    (
        "2026-09-21T04:30:00",
        "2026-09-21T12:30:00+08:00",
        "2026-02-30T04:30:00Z",
        "not-a-time",
    ),
)
def test_operational_read_models_reject_malformed_or_non_utc_json_datetime(
    timestamp: str,
) -> None:
    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView, OwnerReachyStatusView

    reachy = _reachy_payload(observed_at=timestamp)
    reachy["gesture_tests"] = [{"gesture": "nod", "display_text": "Nod once."}]
    with pytest.raises(ValidationError):
        OwnerReachyStatusView.model_validate_json(json.dumps(reachy))
    with pytest.raises(ValidationError):
        OwnerAccessStatusView.model_validate_json(
            json.dumps(
                {
                    "access_mode": "loopback",
                    "lan_https": None,
                    "observed_at": timestamp,
                }
            )
        )


def test_access_status_is_exact_loopback_observation_with_required_null() -> None:
    from tuntun_core.api.operational_read_dtos import OwnerAccessStatusView

    view = OwnerAccessStatusView(
        access_mode="loopback",
        lan_https=None,
        observed_at=_OBSERVED_AT,
    )
    assert view.model_dump(mode="json") == {
        "access_mode": "loopback",
        "lan_https": None,
        "observed_at": "2026-09-21T04:30:00Z",
    }

    invalid_payloads: tuple[dict[str, Any], ...] = (
        {"access_mode": "lan_https", "lan_https": None, "observed_at": _OBSERVED_AT},
        {"access_mode": "loopback", "observed_at": _OBSERVED_AT},
        {
            "access_mode": "loopback",
            "lan_https": {},
            "observed_at": _OBSERVED_AT,
        },
        {
            "access_mode": "loopback",
            "lan_https": None,
            "observed_at": _OBSERVED_AT,
            "updated_at": _OBSERVED_AT,
        },
    )
    for payload in invalid_payloads:
        with pytest.raises(ValidationError):
            OwnerAccessStatusView.model_validate(payload)


def test_operational_read_registry_contains_only_new_closed_models() -> None:
    from tuntun_core.api.dtos import OwnerApiModel
    from tuntun_core.api.operational_read_dtos import (
        OWNER_OPERATIONAL_READ_DTO_MODELS,
        OwnerAccessStatusView,
        OwnerReachyStatusView,
    )

    assert (
        OwnerReachyStatusView,
        OwnerAccessStatusView,
    ) == OWNER_OPERATIONAL_READ_DTO_MODELS
    for model in OWNER_OPERATIONAL_READ_DTO_MODELS:
        assert issubclass(model, OwnerApiModel)
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True

    assert tuple(OwnerReachyStatusView.model_fields) == (
        "state",
        "transport_configured",
        "transport_ready",
        "authenticated_session_available",
        "privacy_closed",
        "gesture_tests",
        "observed_at",
    )
    assert tuple(OwnerAccessStatusView.model_fields) == (
        "access_mode",
        "lan_https",
        "observed_at",
    )


def test_reachy_and_access_mutation_era_schemas_remain_unchanged() -> None:
    expected_hashes = {
        "ReachyView": "c1b058ea389019d8d7c18b95a123aa21ec056cc37f57c31905a8691b93ceac5b",
        "AccessConfigView": "6b5f9258a503f563be9e597229a3ec633d503b930e243f9b1b23757676dfa615",
    }
    actual_hashes: dict[str, str] = {}
    for model in (ReachyView, AccessConfigView):
        canonical = json.dumps(
            model.model_json_schema(), sort_keys=True, separators=(",", ":")
        ).encode()
        actual_hashes[model.__name__] = hashlib.sha256(canonical).hexdigest()
    assert actual_hashes == expected_hashes


def test_reachy_get_does_not_reuse_mutation_era_state() -> None:
    from tuntun_core.api.route_contract import OWNER_API_V1_ROUTES

    rows = {(route.method, route.path): route.response for route in OWNER_API_V1_ROUTES}
    assert rows["GET", "/api/v1/reachy"] == "OwnerReachyStatusView"
    assert rows["GET", "/api/v1/access"] == "OwnerAccessStatusView"
    assert rows["PATCH", "/api/v1/access"] == "AccessConfigView"
