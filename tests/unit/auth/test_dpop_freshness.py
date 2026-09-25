from __future__ import annotations

from datetime import UTC, datetime, timedelta

import pytest
from tuntun_core.services.auth import dpop

_NOW = datetime(2026, 9, 24, 12, 0, tzinfo=UTC)
_IAT = int(_NOW.timestamp())


@pytest.mark.parametrize("offset", [-120, -119.9, 0, 120, 120.999999])
def test_recheck_preserves_exact_integer_second_acceptance(offset):
    dpop.require_dpop_iat_freshness(_IAT, now=_NOW + timedelta(seconds=offset))


@pytest.mark.parametrize("offset", [-121, -120.000001, 121, 121.999999])
def test_recheck_rejects_proof_that_aged_out_during_writer_awaits(offset):
    with pytest.raises(dpop.LoopbackDpopRejected, match="^iat$"):
        dpop.require_dpop_iat_freshness(_IAT, now=_NOW + timedelta(seconds=offset))


@pytest.mark.parametrize("iat", [True, 1.0, "1", None])
def test_recheck_preserves_strict_iat_type(iat):
    with pytest.raises(dpop.LoopbackDpopRejected, match="^iat$"):
        dpop.require_dpop_iat_freshness(iat, now=_NOW)


@pytest.mark.parametrize("now", [None, "2026-09-24", datetime(2026, 9, 24)])
def test_recheck_requires_aware_datetime(now):
    with pytest.raises(TypeError, match="aware datetime"):
        dpop.require_dpop_iat_freshness(_IAT, now=now)
