from __future__ import annotations

from copy import deepcopy
from datetime import UTC, datetime, timedelta, timezone
from typing import Any, cast

import pytest
from pydantic import ValidationError
from tuntun_core.api.provider_budget_read_dtos import (
    OWNER_PROVIDER_BUDGET_READ_DTO_MODELS,
    OwnerActivationEvidenceView,
    OwnerBudgetFreezeView,
    OwnerBudgetView,
    OwnerFxEvidenceView,
    OwnerPriceEvidenceView,
    OwnerProviderListView,
    OwnerProviderView,
    OwnerReviewEvidenceView,
)

NOW = datetime(2026, 9, 21, 8, 0, tzinfo=UTC)
SHA_A = "a" * 64
SHA_B = "b" * 64
SHA_C = "c" * 64
SHA_D = "d" * 64
SHA_E = "e" * 64


def _review(**overrides: Any) -> dict[str, object]:
    value: dict[str, object] = {
        "state": "current",
        "reviewed_at": NOW - timedelta(days=1),
        "expires_at": NOW + timedelta(days=30),
        "source_sha256": SHA_A,
        "dashboard_sha256": SHA_B,
        "hard_limit_micros_usd": 100_000_000,
    }
    value.update(overrides)
    return value


def _price(source: str, **overrides: Any) -> dict[str, object]:
    value: dict[str, object] = {
        "state": "current",
        "pricing_version": "openai-2026-09-21",
        "effective_at": NOW - timedelta(days=1),
        "expires_at": NOW + timedelta(days=30),
        "source_sha256": source,
    }
    value.update(overrides)
    return value


def _activation(state: str = "current") -> dict[str, object]:
    if state == "current":
        return {
            "state": state,
            "issued_at": NOW - timedelta(hours=1),
            "expires_at": NOW + timedelta(hours=1),
        }
    return {"state": state, "issued_at": None, "expires_at": None}


def _route(
    purpose: str,
    category: str,
    model: str,
    source: str,
    *,
    availability: str = "ready",
    review_state: str = "current",
    activation_state: str = "current",
    price_overrides: dict[str, object] | None = None,
) -> dict[str, object]:
    price = _price(source)
    if price_overrides:
        price.update(price_overrides)
    return {
        "purpose": purpose,
        "category": category,
        "model": model,
        "availability": availability,
        "review_state": review_state,
        "pricing": price,
        "activation": _activation(activation_state),
    }


def _openai(**overrides: Any) -> dict[str, object]:
    value: dict[str, object] = {
        "provider": "openai",
        "configuration_enabled": None,
        "toggle_supported": False,
        "availability": "ready",
        "review": _review(),
        "routes": (
            _route("cloud_stt", "stt", "gpt-transcribe", SHA_C),
            _route(
                "cloud_reasoning",
                "llm",
                "gpt-5.6-sol",
                SHA_D,
                activation_state="not_required",
            ),
            _route("cloud_tts", "tts", "tts-1", SHA_E),
        ),
        "updated_at": None,
    }
    value.update(overrides)
    return value


def _provider_list(**overrides: Any) -> dict[str, object]:
    value: dict[str, object] = {
        "generated_at": NOW,
        "runtime_identity_observed_at": NOW - timedelta(seconds=1),
        "fx": {
            "state": "current",
            "fx_version": "mas-2026-09-21",
            "effective_at": NOW - timedelta(days=1),
            "expires_at": NOW + timedelta(days=1),
            "source_sha256": SHA_A,
            "micros_sgd_per_usd": 1_350_000,
        },
        "providers": (_openai(),),
    }
    value.update(overrides)
    return value


def _budget(**overrides: Any) -> dict[str, object]:
    value: dict[str, object] = {
        "generated_at": NOW,
        "month_key": "2026-09",
        "timezone": "Asia/Singapore",
        "soft_limit_micros_sgd": 100_000_000,
        "hard_limit_micros_sgd": 150_000_000,
        "spent_micros_sgd": 40_000_000,
        "reserved_micros_sgd": 10_000_000,
        "projected_micros_sgd": 50_000_000,
        "accounting_state": "recorded",
        "freeze": {"state": "none", "reason_code": None, "recorded_at": None},
        "state": "ok",
        "provider_review_state": "current",
        "pricing_state": "current",
        "updated_at": None,
    }
    value.update(overrides)
    return value


def test_read_models_have_exact_fields_and_strict_frozen_contracts() -> None:
    assert tuple(model.__name__ for model in OWNER_PROVIDER_BUDGET_READ_DTO_MODELS) == (
        "OwnerReviewEvidenceView",
        "OwnerPriceEvidenceView",
        "OwnerFxEvidenceView",
        "OwnerActivationEvidenceView",
        "OwnerProviderRouteView",
        "OwnerProviderView",
        "OwnerProviderListView",
        "OwnerBudgetFreezeView",
        "OwnerBudgetView",
    )
    assert tuple(OwnerReviewEvidenceView.model_fields) == (
        "state",
        "reviewed_at",
        "expires_at",
        "source_sha256",
        "dashboard_sha256",
        "hard_limit_micros_usd",
    )
    assert tuple(OwnerProviderView.model_fields) == (
        "provider",
        "configuration_enabled",
        "toggle_supported",
        "availability",
        "review",
        "routes",
        "updated_at",
    )
    assert tuple(OwnerBudgetView.model_fields) == (
        "generated_at",
        "month_key",
        "timezone",
        "soft_limit_micros_sgd",
        "hard_limit_micros_sgd",
        "spent_micros_sgd",
        "reserved_micros_sgd",
        "projected_micros_sgd",
        "accounting_state",
        "freeze",
        "state",
        "provider_review_state",
        "pricing_state",
        "updated_at",
    )
    for model in OWNER_PROVIDER_BUDGET_READ_DTO_MODELS:
        assert model.model_config.get("strict") is True
        assert model.model_config.get("extra") == "forbid"
        assert model.model_config.get("frozen") is True

    parsed = OwnerProviderListView.model_validate(_provider_list())
    with pytest.raises(ValidationError):
        parsed.generated_at = NOW + timedelta(seconds=1)
    with pytest.raises(ValidationError, match="unexpected"):
        OwnerProviderListView.model_validate(_provider_list(unexpected=True))


@pytest.mark.parametrize(
    ("state", "metadata"),
    [
        ("missing", False),
        ("invalid", False),
        ("not_yet_valid", True),
        ("stale", True),
        ("not_covered", True),
        ("unavailable", True),
        ("drifted", True),
        ("current", True),
    ],
)
def test_review_states_require_truthful_complete_evidence(state: str, metadata: bool) -> None:
    payload = _review(state=state)
    if not metadata:
        payload.update(
            reviewed_at=None,
            expires_at=None,
            source_sha256=None,
            dashboard_sha256=None,
            hard_limit_micros_usd=None,
        )
    assert OwnerReviewEvidenceView.model_validate(payload).state == state

    broken = deepcopy(payload)
    broken["source_sha256"] = None if metadata else SHA_A
    with pytest.raises(ValidationError, match="review evidence"):
        OwnerReviewEvidenceView.model_validate(broken)


def test_evidence_contracts_reject_bad_intervals_values_and_unknown_states() -> None:
    assert OwnerReviewEvidenceView.model_validate(
        _review(reviewed_at=NOW, expires_at=NOW + timedelta(days=90))
    ).expires_at == NOW + timedelta(days=90)
    with pytest.raises(ValidationError, match="90 days"):
        OwnerReviewEvidenceView.model_validate(
            _review(reviewed_at=NOW, expires_at=NOW + timedelta(days=90, microseconds=1))
        )
    for bad in (True, 100_000_000.0, 0, 100_000_001):
        with pytest.raises(ValidationError):
            OwnerReviewEvidenceView.model_validate(_review(hard_limit_micros_usd=bad))
    with pytest.raises(ValidationError):
        OwnerReviewEvidenceView.model_validate(_review(state="rejected"))
    with pytest.raises(ValidationError):
        OwnerReviewEvidenceView.model_validate(_review(source_sha256="0" * 64))
    with pytest.raises(ValidationError, match="UTC"):
        OwnerReviewEvidenceView.model_validate(
            _review(reviewed_at=NOW.astimezone(timezone(timedelta(hours=8))))
        )

    missing_price = {
        "state": "missing",
        "pricing_version": None,
        "effective_at": None,
        "expires_at": None,
        "source_sha256": None,
    }
    assert OwnerPriceEvidenceView.model_validate(missing_price).state == "missing"
    assert OwnerPriceEvidenceView.model_validate(missing_price | {"state": "ambiguous"}).state == (
        "ambiguous"
    )
    with pytest.raises(ValidationError, match="price evidence"):
        OwnerPriceEvidenceView.model_validate(missing_price | {"pricing_version": "v1"})

    fx = _provider_list()["fx"]
    assert isinstance(fx, dict)
    for bad in (True, 1_350_000.0, 0, 10_000_001):
        with pytest.raises(ValidationError):
            OwnerFxEvidenceView.model_validate(fx | {"micros_sgd_per_usd": bad})
    with pytest.raises(ValidationError):
        OwnerFxEvidenceView.model_validate(fx | {"state": "ambiguous"})


def test_provider_list_requires_exact_frozen_routes_and_preserves_distinct_price_hashes() -> None:
    parsed = OwnerProviderListView.model_validate(_provider_list())
    openai = parsed.providers[0]
    assert tuple((route.purpose, route.category, route.model) for route in openai.routes) == (
        ("cloud_stt", "stt", "gpt-transcribe"),
        ("cloud_reasoning", "llm", "gpt-5.6-sol"),
        ("cloud_tts", "tts", "tts-1"),
    )
    assert tuple(route.pricing.source_sha256 for route in openai.routes) == (
        SHA_C,
        SHA_D,
        SHA_E,
    )
    assert openai.updated_at is None

    for routes in (
        openai.routes[:-1],
        (openai.routes[0], openai.routes[0], openai.routes[2]),
        (openai.routes[1], openai.routes[0], openai.routes[2]),
    ):
        payload = _provider_list(
            providers=(_openai(routes=tuple(route.model_dump() for route in routes)),)
        )
        with pytest.raises(ValidationError, match="frozen OpenAI route matrix"):
            OwnerProviderListView.model_validate(payload)


def test_route_review_states_preserve_facts_and_use_frozen_aggregate_precedence() -> None:
    routes = list(cast(tuple[dict[str, object], ...], _openai()["routes"]))
    routes[1] = routes[1] | {"availability": "blocked", "review_state": "not_covered"}
    provider = _openai(
        availability="blocked",
        review=_review(state="not_covered"),
        routes=tuple(routes),
    )
    parsed = OwnerProviderListView.model_validate(_provider_list(providers=(provider,)))
    assert tuple(route.review_state for route in parsed.providers[0].routes) == (
        "current",
        "not_covered",
        "current",
    )
    with pytest.raises(ValidationError, match="runtime identity"):
        OwnerProviderListView.model_validate(
            _provider_list(
                providers=(provider,),
                runtime_identity_observed_at=None,
            )
        )
    with pytest.raises(ValidationError, match="aggregate"):
        OwnerProviderView.model_validate(provider | {"review": _review(state="stale")})
    contradictory_routes = list(routes)
    contradictory_routes[0] = contradictory_routes[0] | {
        "availability": "blocked",
        "review_state": "stale",
    }
    contradictory_provider = _openai(
        availability="blocked",
        review=_review(state="not_covered"),
        routes=tuple(contradictory_routes),
    )
    with pytest.raises(ValidationError, match="route review"):
        OwnerProviderListView.model_validate(_provider_list(providers=(contradictory_provider,)))


def test_catalog_versions_and_identity_observation_are_truthful() -> None:
    value = _provider_list()
    value["fx"] = value["fx"] | {"fx_version": "मास-汇率-2026-09-21"}  # type: ignore[operator]
    routes = list(value["providers"][0]["routes"])  # type: ignore[index]
    routes[0] = routes[0] | {
        "pricing": routes[0]["pricing"] | {"pricing_version": "मूल्य-価格-2026-09-21"}
    }
    value["providers"][0]["routes"] = tuple(routes)  # type: ignore[index]
    parsed = OwnerProviderListView.model_validate(value)
    assert parsed.fx.fx_version == "मास-汇率-2026-09-21"
    with pytest.raises(ValidationError):
        OwnerProviderListView.model_validate(
            value | {"fx": value["fx"] | {"fx_version": "bad\nversion"}}  # type: ignore[operator]
        )
    with pytest.raises(ValidationError, match="runtime identity"):
        OwnerProviderListView.model_validate(_provider_list(runtime_identity_observed_at=None))


def test_provider_configuration_activation_fx_and_aggregate_states_are_consistent() -> None:
    qwen_disabled = {
        "provider": "qwen",
        "configuration_enabled": False,
        "toggle_supported": True,
        "availability": "disabled",
        "review": None,
        "routes": (),
        "updated_at": None,
    }
    parsed = OwnerProviderListView.model_validate(
        _provider_list(providers=(_openai(), qwen_disabled))
    )
    assert tuple(provider.provider for provider in parsed.providers) == ("openai", "qwen")
    with pytest.raises(ValidationError, match="Qwen"):
        OwnerProviderView.model_validate(qwen_disabled | {"availability": "ready"})
    with pytest.raises(ValidationError, match="OpenAI"):
        OwnerProviderView.model_validate(_openai(configuration_enabled=True))

    stale_fx = {
        "state": "stale",
        "fx_version": "mas-2026-09-21",
        "effective_at": NOW - timedelta(days=2),
        "expires_at": NOW - timedelta(seconds=1),
        "source_sha256": SHA_A,
        "micros_sgd_per_usd": 1_350_000,
    }
    openai_routes = cast(tuple[dict[str, object], ...], _openai()["routes"])
    blocked_routes = tuple(route | {"availability": "blocked"} for route in openai_routes)
    blocked_openai = _openai(availability="blocked", routes=blocked_routes)
    assert (
        OwnerProviderListView.model_validate(
            _provider_list(fx=stale_fx, providers=(blocked_openai,))
        ).fx.state
        == "stale"
    )
    with pytest.raises(ValidationError, match="blocked route"):
        OwnerProviderListView.model_validate(_provider_list(fx=stale_fx))

    unavailable_route = _route(
        "cloud_stt",
        "stt",
        "gpt-transcribe",
        SHA_C,
        availability="unavailable",
        activation_state="unavailable",
    )
    with pytest.raises(ValidationError, match="aggregate"):
        OwnerProviderView.model_validate(
            _openai(routes=(unavailable_route, *_openai()["routes"][1:]))  # type: ignore[index]
        )


def test_provider_list_checks_state_timestamps_against_generation_time() -> None:
    future_price = _route(
        "cloud_stt",
        "stt",
        "gpt-transcribe",
        SHA_C,
        availability="blocked",
        price_overrides={
            "state": "not_yet_valid",
            "effective_at": NOW + timedelta(seconds=1),
            "expires_at": NOW + timedelta(days=1),
        },
    )
    routes = (future_price, *_openai()["routes"][1:])  # type: ignore[index]
    assert (
        OwnerProviderListView.model_validate(
            _provider_list(providers=(_openai(availability="blocked", routes=routes),))
        )
        .providers[0]
        .routes[0]
        .pricing.state
        == "not_yet_valid"
    )

    invalid_time = deepcopy(_provider_list())
    invalid_time["providers"][0]["routes"][0]["pricing"]["effective_at"] = NOW + timedelta(  # type: ignore[index]
        seconds=1
    )
    with pytest.raises(ValidationError, match="current price"):
        OwnerProviderListView.model_validate(invalid_time)


def test_budget_allows_exact_aggregate_limit_and_rejects_bool_float_or_wrong_sum() -> None:
    maximum = 9_000_000_000_000_000
    parsed = OwnerBudgetView.model_validate(
        _budget(
            spent_micros_sgd=maximum - 1,
            reserved_micros_sgd=1,
            projected_micros_sgd=maximum,
            state="hard_stopped",
        )
    )
    assert parsed.projected_micros_sgd == maximum
    for bad in (True, 1.0, maximum + 1):
        with pytest.raises(ValidationError):
            OwnerBudgetView.model_validate(_budget(spent_micros_sgd=bad))
    with pytest.raises(ValidationError, match="exactly"):
        OwnerBudgetView.model_validate(_budget(projected_micros_sgd=49_999_999))


def test_budget_accounting_freeze_and_precedence_states_are_truthful() -> None:
    unavailable = OwnerBudgetView.model_validate(
        _budget(
            spent_micros_sgd=None,
            reserved_micros_sgd=None,
            projected_micros_sgd=None,
            accounting_state="unavailable",
            state="unavailable",
        )
    )
    assert unavailable.projected_micros_sgd is None
    with pytest.raises(ValidationError, match="accounting"):
        OwnerBudgetView.model_validate(_budget(spent_micros_sgd=None, accounting_state="recorded"))

    freeze = {
        "state": "present",
        "reason_code": "privacy_shield",
        "recorded_at": NOW - timedelta(seconds=1),
    }
    assert OwnerBudgetView.model_validate(_budget(freeze=freeze, state="hard_stopped")).state == (
        "hard_stopped"
    )
    with pytest.raises(ValidationError, match="freeze"):
        OwnerBudgetView.model_validate(_budget(freeze=freeze, state="ok"))
    with pytest.raises(ValidationError, match="freeze evidence"):
        OwnerBudgetFreezeView.model_validate(
            {"state": "invalid", "reason_code": "privacy_shield", "recorded_at": NOW}
        )

    invalid_freeze = {"state": "invalid", "reason_code": None, "recorded_at": None}
    with pytest.raises(ValidationError, match="unknown accounting"):
        OwnerBudgetView.model_validate(_budget(freeze=invalid_freeze, state="hard_stopped"))
    assert (
        OwnerBudgetView.model_validate(
            _budget(
                accounting_state="unknown",
                freeze=invalid_freeze,
                state="hard_stopped",
            )
        ).accounting_state
        == "unknown"
    )
    unknown_overage_freeze = {
        "state": "present",
        "reason_code": "provider_usage_partial_unknown_overage",
        "recorded_at": NOW - timedelta(seconds=1),
    }
    with pytest.raises(ValidationError, match="unknown accounting"):
        OwnerBudgetView.model_validate(_budget(freeze=unknown_overage_freeze, state="hard_stopped"))
    assert (
        OwnerBudgetView.model_validate(
            _budget(
                accounting_state="unknown",
                freeze=unknown_overage_freeze,
                state="hard_stopped",
            )
        ).accounting_state
        == "unknown"
    )
    for unreadable_freeze in (invalid_freeze, unknown_overage_freeze):
        unreadable = OwnerBudgetView.model_validate(
            _budget(
                accounting_state="unavailable",
                freeze=unreadable_freeze,
                projected_micros_sgd=None,
                reserved_micros_sgd=None,
                spent_micros_sgd=None,
                state="hard_stopped",
            )
        )
        assert unreadable.accounting_state == "unavailable"
        assert unreadable.state == "hard_stopped"

    assert (
        OwnerBudgetView.model_validate(
            _budget(spent_micros_sgd=90_000_000, projected_micros_sgd=100_000_000)
        ).state
        == "ok"
    )
    assert (
        OwnerBudgetView.model_validate(
            _budget(
                spent_micros_sgd=100_000_000,
                reserved_micros_sgd=1,
                projected_micros_sgd=100_000_001,
                state="soft_warning",
            )
        ).state
        == "soft_warning"
    )
    assert (
        OwnerBudgetView.model_validate(
            _budget(
                spent_micros_sgd=140_000_000,
                reserved_micros_sgd=10_000_000,
                projected_micros_sgd=150_000_000,
                state="soft_warning",
            )
        ).state
        == "soft_warning"
    )
    with pytest.raises(ValidationError, match="provider"):
        OwnerBudgetView.model_validate(_budget(provider_review_state="stale"))


def test_budget_requires_singapore_month_and_null_aggregate_timestamp() -> None:
    assert OwnerBudgetView.model_validate(_budget()).updated_at is None
    with pytest.raises(ValidationError):
        OwnerBudgetView.model_validate(_budget(updated_at=NOW))
    with pytest.raises(ValidationError, match="month_key"):
        OwnerBudgetView.model_validate(_budget(month_key="2026-08"))
    with pytest.raises(ValidationError, match="recorded_at"):
        OwnerBudgetView.model_validate(
            _budget(
                freeze={
                    "state": "present",
                    "reason_code": "privacy_shield",
                    "recorded_at": NOW + timedelta(seconds=1),
                },
                state="hard_stopped",
            )
        )


def test_required_nullable_fields_cannot_be_omitted() -> None:
    for model, payload, field in (
        (OwnerReviewEvidenceView, _review(), "hard_limit_micros_usd"),
        (OwnerActivationEvidenceView, _activation(), "expires_at"),
        (OwnerProviderListView, _provider_list(), "runtime_identity_observed_at"),
        (OwnerBudgetView, _budget(), "updated_at"),
    ):
        del payload[field]
        with pytest.raises(ValidationError, match=field):
            model.model_validate(payload)
