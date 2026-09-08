from __future__ import annotations

import sqlite3
from pathlib import Path
from typing import Literal, cast

from tuntun_core.services.resilience.faults import FaultPolicy
from tuntun_core.services.resilience.recovery import RestartRecovery

BoundaryName = Literal[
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
]
InjectionPoint = Literal["before", "after"]

BOUNDARIES: tuple[BoundaryName, ...] = (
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


class InjectedBoundaryFailure(RuntimeError):
    pass


class _ErrorSafeLatch:
    def __init__(self, events: list[str]) -> None:
        self._events = events

    async def enter_error_safe(self, reason: str) -> None:
        if reason != "restart_reconciliation_failed":
            raise ValueError("unexpected recovery reason")
        self._events.append("error_safe")


class BoundaryFaultRuntime:
    """Content-free crash/restart harness around the production recovery policy.

    The SQLite ledger contains boundary names and idempotency keys only. The supplied
    sentinel is held in ephemeral memory so recovery can prove it is discarded without
    ever writing private test content to a diagnostic or durable row.
    """

    def __init__(self, *, ledger_path: Path, private_sentinel: str) -> None:
        if not ledger_path.is_absolute():
            raise ValueError("fault ledger path must be absolute")
        if type(private_sentinel) is not str or not private_sentinel:
            raise ValueError("private sentinel required")
        self._ledger_path = ledger_path
        self._private_sentinel = private_sentinel
        self._ephemeral_private: str | None = private_sentinel
        self._public_diagnostics: list[str] = []
        self._recovery_events: list[str] = []
        self.state = "running"
        self.recovery_steps: tuple[str, ...] = ()
        self._initialize_ledger()

    def _connect(self) -> sqlite3.Connection:
        connection = sqlite3.connect(self._ledger_path, isolation_level=None)
        connection.execute("PRAGMA foreign_keys = ON")
        return connection

    def _initialize_ledger(self) -> None:
        self._ledger_path.parent.mkdir(parents=True, exist_ok=True)
        with self._connect() as connection:
            connection.execute(
                "CREATE TABLE boundary_effects ("
                "effect_key TEXT PRIMARY KEY,"
                "boundary TEXT NOT NULL UNIQUE,"
                "execution_count INTEGER NOT NULL CHECK(execution_count = 1)"
                ")"
            )

    async def run_and_restart(self, *, boundary: str, injection: str) -> None:
        target = self._require_boundary(boundary)
        point = self._require_injection(injection)
        try:
            await self._run_attempt(target=target, injection=point)
        except InjectedBoundaryFailure as error:
            decision = FaultPolicy().decide(error)
            self.state = decision.runtime_state
            await self._recover()
        else:
            raise AssertionError("fault injection did not fire")
        await self._run_attempt(target=None, injection=None)

    async def _run_attempt(
        self,
        *,
        target: BoundaryName | None,
        injection: InjectionPoint | None,
    ) -> None:
        for boundary in BOUNDARIES:
            if boundary == target and injection == "before":
                raise InjectedBoundaryFailure("state_boundary_failed")
            self._apply_effect_once(boundary)
            if boundary == target and injection == "after":
                raise InjectedBoundaryFailure("state_boundary_failed")

    def _apply_effect_once(self, boundary: BoundaryName) -> None:
        effect_key = f"phase1-boundary:{boundary}"
        with self._connect() as connection:
            connection.execute("BEGIN IMMEDIATE")
            cursor = connection.execute(
                "INSERT OR IGNORE INTO boundary_effects"
                "(effect_key,boundary,execution_count) VALUES(?,?,1)",
                (effect_key, boundary),
            )
            connection.execute("COMMIT")
        if cursor.rowcount == 1:
            self._public_diagnostics.append(f"completed:{boundary}")

    async def _recover(self) -> None:
        async def settle_ambiguous() -> None:
            self._recovery_events.append("settle_ambiguous")
            self._require_ledger_integrity()

        async def reconcile_idempotency() -> None:
            self._recovery_events.append("reconcile_idempotency")
            if self.duplicate_effects():
                raise RuntimeError("duplicate boundary effect")

        async def discard_stale_media() -> None:
            self._recovery_events.append("discard_stale_media")
            self._ephemeral_private = None

        async def preserve_unapproved_proposals() -> None:
            self._recovery_events.append("preserve_unapproved_proposals")

        recovery = RestartRecovery(
            settle_ambiguous=settle_ambiguous,
            reconcile_idempotency=reconcile_idempotency,
            discard_stale_media=discard_stale_media,
            preserve_unapproved_proposals=preserve_unapproved_proposals,
            error_safe=_ErrorSafeLatch(self._recovery_events),
        )
        report = await recovery.reconcile()
        self.recovery_steps = report.completed_steps

    def _require_ledger_integrity(self) -> None:
        with self._connect() as connection:
            result = connection.execute("PRAGMA integrity_check").fetchone()
        if result != ("ok",):
            raise RuntimeError("fault ledger integrity failed")

    @property
    def completed_boundaries(self) -> tuple[str, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT boundary FROM boundary_effects ORDER BY rowid"
            ).fetchall()
        return tuple(cast(str, row[0]) for row in rows)

    def duplicate_effects(self) -> tuple[str, ...]:
        with self._connect() as connection:
            rows = connection.execute(
                "SELECT boundary FROM boundary_effects "
                "GROUP BY boundary HAVING COUNT(*) != 1 OR MAX(execution_count) != 1 "
                "ORDER BY boundary"
            ).fetchall()
        return tuple(cast(str, row[0]) for row in rows)

    def private_sentinels(self) -> tuple[str, ...]:
        return tuple(
            diagnostic
            for diagnostic in self._public_diagnostics
            if self._private_sentinel in diagnostic
        )

    @staticmethod
    def _require_boundary(value: str) -> BoundaryName:
        if type(value) is not str or value not in BOUNDARIES:
            raise ValueError("state boundary unknown")
        return cast(BoundaryName, value)

    @staticmethod
    def _require_injection(value: str) -> InjectionPoint:
        if type(value) is not str or value not in {"before", "after"}:
            raise ValueError("fault injection point unknown")
        return cast(InjectionPoint, value)
