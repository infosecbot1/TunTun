from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Protocol

from tuntun_edge.transport.commissioning import CommissioningStateV1
from tuntun_edge.transport.reachy_local_ceremony import (
    ReachyLocalCeremonyError,
    ReachyLocalCeremonyInputPaths,
    _absolute_lexical_path,
)


@dataclass(frozen=True, slots=True)
class ReachyCommissioningRoots:
    input_descriptor_path: Path
    pinned_host_key_path: Path
    dhcp_reservations_path: Path
    state_root: Path
    private_material_root: Path
    certificate_root: Path
    issuer_state_root: Path
    operator_state_root: Path
    one_time_code_receipt_root: Path

    def input_paths(self) -> ReachyLocalCeremonyInputPaths:
        return ReachyLocalCeremonyInputPaths(
            descriptor_path=self.input_descriptor_path,
            pinned_host_key_path=self.pinned_host_key_path,
            dhcp_reservations_path=self.dhcp_reservations_path,
        )


PRODUCTION_ROOTS = ReachyCommissioningRoots(
    input_descriptor_path=Path("/etc/tuntun/reachy/commissioning.json"),
    pinned_host_key_path=Path("/etc/tuntun/reachy/pinned-host-key.sha256"),
    dhcp_reservations_path=Path("/etc/tuntun/reachy/dhcp-reservations.json"),
    state_root=Path("/var/lib/tuntun/reachy/commissioning"),
    private_material_root=Path("/var/lib/tuntun/reachy/private"),
    certificate_root=Path("/var/lib/tuntun/reachy/certificates"),
    issuer_state_root=Path("/var/lib/tuntun/reachy/issuer-state"),
    operator_state_root=Path("/var/lib/tuntun/reachy"),
    one_time_code_receipt_root=Path("/var/lib/tuntun/reachy/one-time-code-receipts"),
)


class ReachyCommissioningCompositionPort(Protocol):
    def resume_current_activation(self) -> CommissioningStateV1: ...

    def commission(self, one_time_code: str) -> CommissioningStateV1: ...

    def recommission(self, one_time_code: str) -> CommissioningStateV1: ...

    def revoke(self, one_time_code: str) -> CommissioningStateV1: ...


def explicit_test_roots(root: Path) -> ReachyCommissioningRoots:
    base = _absolute_lexical_path(root) / "tuntun-reachy"
    return ReachyCommissioningRoots(
        input_descriptor_path=base / "etc" / "tuntun" / "reachy" / "commissioning.json",
        pinned_host_key_path=base / "etc" / "tuntun" / "reachy" / "pinned-host-key.sha256",
        dhcp_reservations_path=base / "etc" / "tuntun" / "reachy" / "dhcp-reservations.json",
        state_root=base / "var" / "lib" / "tuntun" / "reachy" / "commissioning",
        private_material_root=base / "var" / "lib" / "tuntun" / "reachy" / "private",
        certificate_root=base / "var" / "lib" / "tuntun" / "reachy" / "certificates",
        issuer_state_root=base / "var" / "lib" / "tuntun" / "reachy" / "issuer-state",
        operator_state_root=base / "var" / "lib" / "tuntun" / "reachy",
        one_time_code_receipt_root=(
            base / "var" / "lib" / "tuntun" / "reachy" / "one-time-code-receipts"
        ),
    )


def build_production_commissioning() -> ReachyCommissioningCompositionPort:
    raise ReachyLocalCeremonyError("unsafe Reachy local ceremony")


def _validated_roots(roots: ReachyCommissioningRoots) -> ReachyCommissioningRoots:
    return ReachyCommissioningRoots(
        input_descriptor_path=_absolute_lexical_path(roots.input_descriptor_path),
        pinned_host_key_path=_absolute_lexical_path(roots.pinned_host_key_path),
        dhcp_reservations_path=_absolute_lexical_path(roots.dhcp_reservations_path),
        state_root=_absolute_lexical_path(roots.state_root),
        private_material_root=_absolute_lexical_path(roots.private_material_root),
        certificate_root=_absolute_lexical_path(roots.certificate_root),
        issuer_state_root=_absolute_lexical_path(roots.issuer_state_root),
        operator_state_root=_absolute_lexical_path(roots.operator_state_root),
        one_time_code_receipt_root=_absolute_lexical_path(roots.one_time_code_receipt_root),
    )


def _operator_state_repository_root(roots: ReachyCommissioningRoots) -> Path:
    return roots.operator_state_root
