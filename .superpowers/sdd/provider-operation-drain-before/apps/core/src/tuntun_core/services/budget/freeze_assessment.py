"""Bounded interpretation of recorded budget-freeze metadata, never authority."""

from __future__ import annotations

import re
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Annotated, Literal, Self
from uuid import UUID

from pydantic import Field, model_validator
from tuntun_contracts.base import ContractModel, parse_contract_json
from tuntun_core.services.budget.pricing import MAX_AGGREGATE_MICROS_SGD
from tuntun_core.services.providers.defaults import MAX_LOCAL_HARD_LIMIT_MICROS_SGD
from tuntun_core.services.storage_time import parse_utc_storage

type BudgetFreezeReason = Literal[
    "provider_usage_partial_unknown_overage",
    "provider_usage_missing_unknown_overage",
    "provider_usage_out_of_range_unknown_overage",
    "budget_total_missing_unknown_overage",
    "budget_total_invalid_unknown_overage",
    "hard_cap_actual_exceeded",
    "estimate_overrun",
    "privacy_shield",
    "deployment_lifecycle",
]

_UNKNOWN_REASONS: frozenset[BudgetFreezeReason] = frozenset(
    (
        "provider_usage_partial_unknown_overage",
        "provider_usage_missing_unknown_overage",
        "provider_usage_out_of_range_unknown_overage",
        "budget_total_missing_unknown_overage",
        "budget_total_invalid_unknown_overage",
    )
)
_LIFECYCLE_REASONS: frozenset[BudgetFreezeReason] = frozenset(
    ("privacy_shield", "deployment_lifecycle")
)


class _FreezeReceipt(ContractModel):
    reason_code: BudgetFreezeReason
    month_key: str
    overage_known: bool
    effective_micros_sgd: Annotated[int, Field(ge=0, le=MAX_AGGREGATE_MICROS_SGD)] | None
    hard_limit_micros_sgd: Annotated[int, Field(ge=0, le=MAX_LOCAL_HARD_LIMIT_MICROS_SGD)] | None
    reservation_id: UUID | None

    @model_validator(mode="after")
    def coherent_reason(self) -> Self:
        if self.reason_code in _LIFECYCLE_REASONS:
            if self.overage_known or any(
                value is not None
                for value in (
                    self.effective_micros_sgd,
                    self.hard_limit_micros_sgd,
                    self.reservation_id,
                )
            ):
                raise ValueError("lifecycle freeze fields are inconsistent")
            return self
        if (
            self.hard_limit_micros_sgd is None
            or self.reservation_id is None
            or self.reservation_id.int == 0
        ):
            raise ValueError("budget freeze binding is missing")
        if self.reason_code in _UNKNOWN_REASONS:
            if self.overage_known or self.effective_micros_sgd is not None:
                raise ValueError("unknown-overage freeze fields are inconsistent")
        elif (
            not self.overage_known
            or self.effective_micros_sgd is None
            or (
                self.reason_code == "hard_cap_actual_exceeded"
                and self.effective_micros_sgd <= self.hard_limit_micros_sgd
            )
        ):
            raise ValueError("known-overage freeze fields are inconsistent")
        return self


@dataclass(frozen=True, slots=True)
class BudgetFreezeAssessment:
    state: Literal["none", "present", "invalid"]
    reason_code: BudgetFreezeReason | None
    recorded_at: datetime | None
    unknown_accounting: bool
    reservation_id: UUID | None


def assess_budget_freeze(
    row: object,
    *,
    month_key: str,
    observed_at: datetime,
) -> BudgetFreezeAssessment:
    """Assess a (value_json, version, updated_at) row without trusting its scope.

    A present but invalid marker still freezes enforcement. A caller must also
    validate any returned reservation against its authenticated household/month
    before publishing the recorded metadata. This function does no SQL or I/O.
    """
    if (
        type(month_key) is not str
        or re.fullmatch(r"[0-9]{4}-(?:0[1-9]|1[0-2])", month_key) is None
        or month_key.startswith("0000-")
    ):
        raise ValueError("budget_freeze_month_invalid")
    if type(observed_at) is not datetime or observed_at.utcoffset() != timedelta(0):
        raise ValueError("budget_freeze_observation_invalid")
    if row is None:
        return BudgetFreezeAssessment("none", None, None, False, None)
    try:
        if type(row) is not tuple or len(row) != 3:
            raise ValueError("budget_freeze_row_invalid")
        raw, version, updated_at = row
        if type(raw) is not str or type(version) is not int or version < 1:
            raise ValueError("budget_freeze_storage_invalid")
        # Check character count before UTF-8 encoding to bound allocation too.
        if not 1 <= len(raw) <= 2048:
            raise ValueError("budget_freeze_size_invalid")
        receipt = parse_contract_json(
            _FreezeReceipt,
            raw.encode("utf-8", errors="strict"),
            max_bytes=2048,
            require_canonical=True,
        )
        recorded_at = parse_utc_storage(updated_at)
        if receipt.month_key != month_key or recorded_at > observed_at:
            raise ValueError("budget_freeze_scope_invalid")
        return BudgetFreezeAssessment(
            "present",
            receipt.reason_code,
            recorded_at,
            receipt.reason_code in _UNKNOWN_REASONS,
            receipt.reservation_id,
        )
    except (TypeError, ValueError, UnicodeError, OverflowError):
        return BudgetFreezeAssessment("invalid", None, None, True, None)


__all__ = ("BudgetFreezeAssessment", "BudgetFreezeReason", "assess_budget_freeze")
