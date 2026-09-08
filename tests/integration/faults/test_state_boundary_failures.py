from __future__ import annotations

from pathlib import Path

import pytest

from tests.integration.faults.state_boundary_support import (
    BOUNDARIES,
    BoundaryFaultRuntime,
)


@pytest.mark.asyncio
@pytest.mark.parametrize("injection", ("before", "after"))
@pytest.mark.parametrize("boundary", BOUNDARIES)
async def test_failure_is_safe_and_effects_are_unique_after_restart(
    tmp_path: Path,
    boundary: str,
    injection: str,
) -> None:
    private_sentinel = "synthetic-private-boundary-sentinel"
    ledger_path = tmp_path / "content-free-fault-ledger.sqlite3"
    runtime = BoundaryFaultRuntime(
        ledger_path=ledger_path,
        private_sentinel=private_sentinel,
    )

    await runtime.run_and_restart(boundary=boundary, injection=injection)

    assert runtime.state in {
        "offline_essential",
        "error_safe",
        "privacy_degraded_edge_blocked",
    }
    assert runtime.completed_boundaries == BOUNDARIES
    assert runtime.duplicate_effects() == ()
    assert runtime.private_sentinels() == ()
    assert private_sentinel.encode() not in ledger_path.read_bytes()
    assert runtime.recovery_steps == (
        "settle_ambiguous",
        "reconcile_idempotency",
        "discard_stale_media",
        "preserve_unapproved_proposals",
    )


def test_boundary_matrix_is_exact_and_closed() -> None:
    assert BOUNDARIES == (
        "wake",
        "session",
        "audio",
        "stt",
        "identity",
        "policy",
        "recall",
        "redaction",
        "budget",
        "llm",
        "validation",
        "tts",
        "playback",
        "proposal",
        "audit",
        "timer",
        "export",
        "backup",
        "restore",
        "privacy_ack",
    )
    assert len(BOUNDARIES) == len(set(BOUNDARIES)) == 20
