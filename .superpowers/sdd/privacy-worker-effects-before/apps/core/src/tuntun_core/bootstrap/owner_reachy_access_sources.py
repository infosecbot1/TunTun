"""Exact process-owned sources for authenticated owner status observations."""

from __future__ import annotations

from dataclasses import dataclass

from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel
from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore


@dataclass(frozen=True, slots=True, repr=False)
class OwnerReachyAccessReadSources:
    boundary: OwnerApiBoundaryConfig
    supervisor: ReachyTransportSupervisorState | None
    current_session: CurrentReachySessionChannel | None
    privacy_authority: PrivacyAuthorityStore | None

    def __post_init__(self) -> None:
        if (
            type(self.boundary) is not OwnerApiBoundaryConfig
            or self.boundary.access_mode != "loopback"
            or (self.supervisor is None) != (self.current_session is None)
            or (
                self.supervisor is not None
                and type(self.supervisor) is not ReachyTransportSupervisorState
            )
            or (
                self.current_session is not None
                and type(self.current_session) is not CurrentReachySessionChannel
            )
            or (
                self.privacy_authority is not None
                and type(self.privacy_authority) is not PrivacyAuthorityStore
            )
        ):
            raise TypeError("owner Reachy/access read sources require exact composition")
        self.boundary.__post_init__()

    def __repr__(self) -> str:
        return "OwnerReachyAccessReadSources()"


__all__ = ["OwnerReachyAccessReadSources"]
