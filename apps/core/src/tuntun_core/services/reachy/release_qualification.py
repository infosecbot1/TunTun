from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Protocol
from uuid import UUID

from pydantic import ValidationError
from tuntun_contracts.reachy_assistant_qualification import (
    ReachyBootIdentityV1,
    ReachyNetworkCountersV1,
)

from .operator import ReachyOperatorReader


class ReachyReleaseRunner(Protocol):
    def network_counters(self) -> str: ...

    def reboot(self, wait_seconds: int) -> str: ...

    def boot_identity(self) -> str: ...

    def verify_reboot(self, expected_artifact_sha256: str, before_boot_uuid: UUID) -> str: ...


@dataclass(frozen=True, slots=True)
class LocalReachyReleaseRunner:
    reader: ReachyOperatorReader

    def network_counters(self) -> str:
        del self
        raise RuntimeError("Reachy release runner unavailable")

    def reboot(self, wait_seconds: int) -> str:
        del self, wait_seconds
        raise RuntimeError("Reachy release runner unavailable")

    def boot_identity(self) -> str:
        del self
        raise RuntimeError("Reachy release runner unavailable")

    def verify_reboot(self, expected_artifact_sha256: str, before_boot_uuid: UUID) -> str:
        del self, expected_artifact_sha256, before_boot_uuid
        raise RuntimeError("Reachy release runner unavailable")


@dataclass(frozen=True, slots=True)
class ReachyReleaseQualificationService:
    runner: ReachyReleaseRunner

    @classmethod
    def from_fixed_commissioning(cls) -> ReachyReleaseQualificationService:
        return cls(LocalReachyReleaseRunner(ReachyOperatorReader.from_fixed_owner_file()))

    def network_counters_canonical_json(self) -> str:
        counters = _network_counters(self.runner.network_counters())
        return counters.model_dump_json()

    def reboot_and_wait(self, wait_seconds: int) -> str:
        before = _network_counters(self.runner.network_counters())
        result = self.runner.reboot(wait_seconds)
        after = _boot_identity(self.runner.boot_identity())
        if result != "reboot_verified" or after.boot_uuid == before.boot_uuid:
            raise RuntimeError("Reachy reboot was not proven")
        return "reboot_verified"

    def verify_reboot_canonical_json(
        self,
        *,
        expected_artifact_sha256: str,
        require_synthetic_turn: bool,
    ) -> str:
        if not require_synthetic_turn:
            raise RuntimeError("synthetic turn is required")
        before = _network_counters(self.runner.network_counters())
        value = _loads(self.runner.verify_reboot(expected_artifact_sha256, before.boot_uuid))
        required = {
            "schema_version",
            "managed_app",
            "pairing",
            "public_listeners",
            "offline_essentials",
            "synthetic_turn",
            "installed_artifact_sha256",
            "before_boot_uuid",
            "after_boot_uuid",
            "reboot_witness_sha256",
        }
        if set(value) != required:
            raise RuntimeError("Reachy reboot verification shape")
        if value["schema_version"] != "tuntun.reachy-reboot-verification.v1":
            raise RuntimeError("Reachy reboot verification schema")
        if value["installed_artifact_sha256"] != expected_artifact_sha256:
            raise RuntimeError("Reachy reboot artifact mismatch")
        if value["before_boot_uuid"] != str(before.boot_uuid):
            raise RuntimeError("Reachy reboot witness mismatch")
        UUID(str(value["after_boot_uuid"]))
        if value["after_boot_uuid"] == value["before_boot_uuid"]:
            raise RuntimeError("Reachy reboot witness mismatch")
        return json.dumps(value, sort_keys=True, separators=(",", ":"))


def _loads(raw: str) -> dict[str, object]:
    value = json.loads(raw)
    if type(value) is not dict:
        raise RuntimeError("Reachy release response must be object")
    return value


def _network_counters(raw: str) -> ReachyNetworkCountersV1:
    try:
        return ReachyNetworkCountersV1.model_validate(_loads(raw), strict=True)
    except (ValidationError, ValueError, TypeError) as error:
        raise RuntimeError("Reachy network counters invalid") from error


def _boot_identity(raw: str) -> ReachyBootIdentityV1:
    try:
        return ReachyBootIdentityV1.model_validate(_loads(raw), strict=True)
    except (ValidationError, ValueError, TypeError) as error:
        raise RuntimeError("Reachy boot identity invalid") from error
