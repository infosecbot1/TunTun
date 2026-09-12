from __future__ import annotations

from tuntun_contracts.policy import AssuranceLevel

_ASSURANCE_RANK = {
    AssuranceLevel.GUEST: 0,
    AssuranceLevel.IDENTIFIED: 1,
    AssuranceLevel.CONFIRMED: 2,
    AssuranceLevel.PIN_VERIFIED: 3,
    AssuranceLevel.PASSKEY_VERIFIED: 4,
}


def assurance_satisfies(actual: AssuranceLevel, required: AssuranceLevel) -> bool:
    if actual is AssuranceLevel.RECOVERY_VERIFIED or required is AssuranceLevel.RECOVERY_VERIFIED:
        return actual is required
    return _ASSURANCE_RANK[actual] >= _ASSURANCE_RANK[required]


def required_assurance_floor(
    configured: AssuranceLevel,
    risk_floor: AssuranceLevel,
) -> AssuranceLevel:
    if (
        configured is AssuranceLevel.RECOVERY_VERIFIED
        or risk_floor is AssuranceLevel.RECOVERY_VERIFIED
    ):
        return AssuranceLevel.RECOVERY_VERIFIED
    return configured if _ASSURANCE_RANK[configured] >= _ASSURANCE_RANK[risk_floor] else risk_floor
