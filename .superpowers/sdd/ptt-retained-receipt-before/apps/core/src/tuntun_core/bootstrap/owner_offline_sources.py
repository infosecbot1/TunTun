"""Exact process-owned sources for authenticated owner offline status reads."""

from __future__ import annotations

from dataclasses import dataclass

from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore


@dataclass(frozen=True, slots=True, repr=False)
class OwnerOfflineReadSources:
    boundary: OwnerApiBoundaryConfig
    lifecycle: OfflineAsrStatusLifecycle
    privacy_authority: PrivacyAuthorityStore | None

    def __post_init__(self) -> None:
        if (
            type(self.boundary) is not OwnerApiBoundaryConfig
            or self.boundary.access_mode != "loopback"
            or type(self.lifecycle) is not OfflineAsrStatusLifecycle
            or (
                self.privacy_authority is not None
                and type(self.privacy_authority) is not PrivacyAuthorityStore
            )
        ):
            raise TypeError("owner offline read sources require exact composition")
        self.boundary.__post_init__()

    def __repr__(self) -> str:
        return "OwnerOfflineReadSources()"


__all__ = ["OwnerOfflineReadSources"]
