from __future__ import annotations

from tuntun_contracts.policy import RiskTier

_RISK_RANK = {
    RiskTier.PERSONALIZATION: 0,
    RiskTier.LOW: 1,
    RiskTier.MEDIUM: 2,
    RiskTier.HIGH: 3,
}


def effective_risk(registered: RiskTier, requested: RiskTier) -> RiskTier:
    """Return the stricter tier; callers cannot lower configured policy."""

    return registered if _RISK_RANK[registered] >= _RISK_RANK[requested] else requested
