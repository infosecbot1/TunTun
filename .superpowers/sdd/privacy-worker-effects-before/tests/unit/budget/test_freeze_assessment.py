from __future__ import annotations

import importlib
import importlib.util
import json
from datetime import UTC, datetime, timedelta
from typing import Any
from uuid import UUID

import pytest
from sqlalchemy import create_engine
from tuntun_core.services.budget.guard import BudgetGuard
from tuntun_core.services.storage_time import utc_storage

NOW = datetime(2026, 9, 21, 9, 0, tzinfo=UTC)
RESERVATION = UUID("bbbbbbbb-1234-4321-1234-123456789012")
UNKNOWN_REASONS = (
    "provider_usage_partial_unknown_overage",
    "provider_usage_missing_unknown_overage",
    "provider_usage_out_of_range_unknown_overage",
    "budget_total_missing_unknown_overage",
    "budget_total_invalid_unknown_overage",
)


def _module() -> Any:
    name = "tuntun_core.services.budget.freeze_assessment"
    assert importlib.util.find_spec(name) is not None, "freeze assessment implementation required"
    return importlib.import_module(name)


def _payload(reason: str = "estimate_overrun", **changes: object) -> dict[str, object]:
    lifecycle = reason in ("privacy_shield", "deployment_lifecycle")
    unknown = reason in UNKNOWN_REASONS or lifecycle
    value: dict[str, object] = {
        "reason_code": reason,
        "month_key": "2026-09",
        "overage_known": not unknown,
        "effective_micros_sgd": None if unknown else 151_000_000,
        "hard_limit_micros_sgd": None if lifecycle else 150_000_000,
        "reservation_id": None if lifecycle else str(RESERVATION),
    }
    return {**value, **changes}


def _row(payload: dict[str, object] | None = None) -> tuple[object, object, object]:
    return (
        json.dumps(
            _payload() if payload is None else payload, sort_keys=True, separators=(",", ":")
        ),
        1,
        utc_storage(NOW - timedelta(minutes=1)),
    )


def _assess(row: object, **changes: object) -> Any:
    return _module().assess_budget_freeze(
        row,
        **{"month_key": "2026-09", "observed_at": NOW, **changes},
    )


def test_missing_row_is_unfrozen_without_manufactured_metadata() -> None:
    result = _assess(None)
    assert result.state == "none"
    assert result.reason_code is result.recorded_at is result.reservation_id is None
    assert result.unknown_accounting is False


@pytest.mark.parametrize(
    "reason", (*UNKNOWN_REASONS, "hard_cap_actual_exceeded", "estimate_overrun")
)
def test_budget_guard_shape_preserves_reason_and_reference_without_claiming_invoice(
    reason: str,
) -> None:
    result = _assess(_row(_payload(reason)))
    assert result.state == "present"
    assert result.reason_code == reason
    assert result.recorded_at == NOW - timedelta(minutes=1)
    assert result.reservation_id == RESERVATION
    assert result.unknown_accounting is (reason in UNKNOWN_REASONS)


@pytest.mark.parametrize("reason", ("privacy_shield", "deployment_lifecycle"))
def test_lifecycle_freeze_does_not_imply_unknown_billing(reason: str) -> None:
    result = _assess(_row(_payload(reason)))
    assert result.state == "present"
    assert result.reason_code == reason
    assert result.reservation_id is None
    assert result.unknown_accounting is False


@pytest.mark.parametrize(
    "row",
    [
        (),
        (None, 1, utc_storage(NOW)),
        ("{}", 1, utc_storage(NOW)),
        (_row()[0], True, utc_storage(NOW)),
        (_row()[0], 0, utc_storage(NOW)),
        (_row()[0], -1, utc_storage(NOW)),
        (_row()[0], 1.0, utc_storage(NOW)),
        (_row()[0], "1", utc_storage(NOW)),
        (_row()[0], 1, "2026-09-21T09:00:00Z"),
        (_row()[0], 1, NOW),
        (_row()[0], 1, utc_storage(NOW + timedelta(microseconds=1))),
        (str(_row()[0]) + " ", 1, utc_storage(NOW)),
        (str(_row()[0]).encode(), 1, utc_storage(NOW)),
        ("x" * 2049, 1, utc_storage(NOW)),
        ("\ud800", 1, utc_storage(NOW)),
        [*_row()],
    ],
)
def test_present_but_unreadable_marker_remains_frozen_and_uncertain(row: object) -> None:
    result = _assess(row)
    assert result.state == "invalid"
    assert result.reason_code is result.recorded_at is result.reservation_id is None
    assert result.unknown_accounting is True


@pytest.mark.parametrize(
    "changes",
    [
        {"reason_code": "unknown_reason"},
        {"reason_code": "provider_usage_missing_unknown_overage"},
        {"reason_code": "privacy_shield"},
        {"month_key": "2026-08"},
        {"overage_known": 1},
        {"overage_known": False},
        {"effective_micros_sgd": None},
        {"effective_micros_sgd": True},
        {"effective_micros_sgd": 1.0},
        {"effective_micros_sgd": "1"},
        {"effective_micros_sgd": -1},
        {"effective_micros_sgd": 9_000_000_000_000_001},
        {"hard_limit_micros_sgd": None},
        {"hard_limit_micros_sgd": True},
        {"hard_limit_micros_sgd": 150_000_001},
        {"reservation_id": None},
        {"reservation_id": "00000000-0000-0000-0000-000000000000"},
        {"reservation_id": str(RESERVATION).upper()},
        {"extra": "private raw marker text"},
    ],
)
def test_semantically_invalid_receipt_never_publishes_untrusted_fields(
    changes: dict[str, object],
) -> None:
    result = _assess(_row(_payload(**changes)))
    assert result.state == "invalid"
    assert result.reason_code is result.recorded_at is result.reservation_id is None
    assert result.unknown_accounting is True


def test_duplicate_json_key_is_not_promoted_to_valid_marker() -> None:
    raw = str(_row()[0])
    duplicate = raw[:-1] + ',"overage_known":false}'
    assert _assess((duplicate, 1, utc_storage(NOW))).state == "invalid"


@pytest.mark.parametrize("reason", UNKNOWN_REASONS)
def test_unknown_overage_requires_null_effective_amount(reason: str) -> None:
    assert _assess(_row(_payload(reason, effective_micros_sgd=0))).state == "invalid"


def test_known_hard_cap_freeze_requires_strict_exceed_not_equality() -> None:
    result = _assess(_row(_payload("hard_cap_actual_exceeded", effective_micros_sgd=150_000_000)))
    assert result.state == "invalid"
    valid = _assess(_row(_payload("hard_cap_actual_exceeded", effective_micros_sgd=150_000_001)))
    assert valid.state == "present"


def test_estimate_overrun_may_remain_below_historical_hard_cap() -> None:
    result = _assess(_row(_payload(effective_micros_sgd=25, hard_limit_micros_sgd=100)))
    assert result.state == "present"
    assert result.unknown_accounting is False


def test_safe_aggregate_maximum_and_zero_limit_are_not_per_charge_capped() -> None:
    result = _assess(
        _row(
            _payload(
                "hard_cap_actual_exceeded",
                effective_micros_sgd=9_000_000_000_000_000,
                hard_limit_micros_sgd=0,
            )
        )
    )
    assert result.state == "present"


@pytest.mark.parametrize(
    "changes",
    [
        {"month_key": "0000-09"},
        {"month_key": "2026-13"},
        {"month_key": 202609},
        {"observed_at": NOW.replace(tzinfo=None)},
        {"observed_at": "2026-09-21T09:00:00.000000Z"},
    ],
)
def test_bad_caller_scope_is_not_disguised_as_source_failure(changes: dict[str, object]) -> None:
    with pytest.raises((TypeError, ValueError)):
        _assess(None, **changes)


@pytest.mark.parametrize(
    "reason", (*UNKNOWN_REASONS, "hard_cap_actual_exceeded", "estimate_overrun")
)
def test_actual_guard_writer_records_are_consumed_without_any_write(reason: str) -> None:
    engine = create_engine("sqlite:///:memory:")
    try:
        with engine.begin() as tx:
            tx.exec_driver_sql(
                "CREATE TABLE runtime_settings (key TEXT PRIMARY KEY,value_json TEXT,"
                "version INTEGER,updated_at TEXT)"
            )
            BudgetGuard._record_freeze(
                tx,
                month_key="2026-09",
                reason=reason,
                total=None if reason in UNKNOWN_REASONS else 151_000_000,
                hard_limit=150_000_000,
                reservation_id=RESERVATION,
                now=NOW,
            )
            before = tx.exec_driver_sql("SELECT * FROM runtime_settings ORDER BY key").fetchall()
            row = tx.exec_driver_sql(
                "SELECT value_json,version,updated_at FROM runtime_settings WHERE key=?",
                ("budget.cloud_egress_freeze.2026-09",),
            ).one()
            result = _assess(tuple(row))
            assert result.state == "present"
            assert result.reason_code == reason
            assert result.recorded_at == NOW
            assert result.reservation_id == RESERVATION
            assert result.unknown_accounting is (reason in UNKNOWN_REASONS)
            assert (
                tx.exec_driver_sql("SELECT * FROM runtime_settings ORDER BY key").fetchall()
                == before
            )
    finally:
        engine.dispose()
