# Owner-lockout first DPoP qualification implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. ROOT alone edits Python and runs tools; parallel agents propose/review source in Markdown only.

**Goal:** Qualify genuine replacement login only inside its first real ordinary signed-proof writer, atomic with replay/nonce and actual audit.
**Architecture:** Keep existing normal proof format and current live authority. A factory-checked borrowed-original qualifier authenticates actual login/run, appends real audit and records immutable qualification/CAS4→5. Auth transaction owner retains the closed lease through positive terminal release and all fresh clock observations. Family-writer gating/public exposure remain distinct required later work.
**Tech Stack:** Existing Python/Pydantic/SQLCipher/audit ledger/pytest only.

## Global Constraints

Existing linked worktree; preserve dirty edits. ROOT-only Python/runtime. No Git writes/install/network/listeners/installed DB/credentials/nativeauth/VPN/robot/manual cleanup. Each runtime uses existing venv,180second process-group bound,512MiB disk floor,max2 concurrent groups,unique /private/tmp scratch,no bytecode/pytest cache.
Prior goal turn was verified progress (real login + retention repair); goal remains ACTIVE.

## Task1: Reusable exact existing proof freshness rule

Files: apps/core/src/tuntun_core/services/auth/dpop.py; tests/unit/auth/test_dpop_freshness.py.
Interface: require_dpop_iat_freshness(iat:int, *, now:datetime)->None; this is freshness only, not signature verification.

- [x] Add test below and run bounded existing-venv pytest on it. Expected absent-helper test-body failures.
- [x] Add helper below, call it from LoopbackDpopVerifier.verify replacing the skew computation, and export it in __all__. Preserve the original strict caller iat type guard for narrowing, plus earlier request/time checks and signature/nonce/token/body/JTI logic.
- [x] Run new16 tests plus tests/security/test_loopback_dpop.py. Expected pass.
- [x] Review before using helper in actual final-writer check. No commit.

### Complete test
```python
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
```

### Complete helper
```python
def require_dpop_iat_freshness(iat: int, *, now: datetime) -> None:
    """Recheck the ordinary proof's existing integer-second freshness rule."""
    if type(now) is not datetime or now.tzinfo is None:
        raise TypeError("DPoP verification time must be an aware datetime")
    if type(iat) is not int:
        raise LoopbackDpopRejected("iat")
    if abs(int(now.timestamp()) - iat) > _MAX_IAT_SKEW_SECONDS:
        raise LoopbackDpopRejected("iat")


```

Task1 evidence: absent-helper RED 3ab626; new16+existing8 GREEN 1638c7.
Strict mypy initially rejected lost caller type narrowing (2afa10); original
strict iat type guard restored before helper, mypy GREEN f8abc6. No rule widened.

## Task2: Actual first proof qualification (verified)

Complete reviewed code is in the following appendices, which form this task's
implementation instructions and have been read by ROOT:
- owner-lockout-dpop-tests-delta.md: lazy fixture addition and three native cases.
- owner-lockout-dpop-repository-delta.md: exact SQL projections, four ports,
  current proof validation, sealed13-column receipt INSERT and run CAS4→5.
- owner-lockout-dpop-audit-delta.md: canonical genuine audit and authenticated
  durable SQL reader including terminal load integration.
- owner-lockout-dpop-coordinator-delta.md: borrowed-original qualifier, exact
  factory checks, actual writer refactoring and disabled fail-closed guard.
- owner-lockout-dpop-coordinator-audit-review.md: independent source review.

- [x] Apply three native positive tests and minimal lazy fixture composition.
- [x] Run first native case before production: genuine replacement/login reach
  missing qualifier module in test body (RED 5cf296, 12.26s).
- [x] Apply audit, repository/ports/projection, coordinator and writer deltas.
- [x] Run three genuine native positives and affected strict typing/lint.
- [x] Add finite fault cases; verify full rollback and positive original release.
- [x] Run affected login and ordinary-proof regressions, final static checks.
- [x] Pin final source and record actual evidence, review and remaining scope.

Final evidence: dpop-root-verification.md;13-file dpop-final-pins.json.
12new native +14inherited native +335unit/security/contract passed in separate
bounded groups.335includes16new freshness units; earlier24overlap. Native
collection28=16new unit+12new native. All runtime handles terminal. Corrections
and formatting successors are explicit in the report. No Phase1/home claim.

Runtime remains bounded and ROOT-owned. No Git writes or installed composition.
The subagent workflow is adapted to the binding ROOT-only Python/runtime rule:
agents supply complete source proposals and independent reviews in Markdown.
