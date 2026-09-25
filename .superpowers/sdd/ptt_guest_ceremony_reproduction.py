"""Offline diagnostic only: real guest SQL sessions and unbound PTT safety authority."""

from __future__ import annotations

import asyncio
import json
import sys
from datetime import UTC, datetime
from pathlib import Path
from tempfile import TemporaryDirectory
from uuid import UUID

ROOT = Path(__file__).resolve().parents[2]
for source in (
    "apps/core/src",
    "apps/edge/src",
    "packages/contracts/src",
    "packages/privacy_atomic/src",
    "packages/testing/src",
):
    sys.path.insert(0, str(ROOT / source))

from alembic import command
from alembic.config import Config
from alembic.script import ScriptDirectory

from tuntun_contracts.budget import BudgetReconciliationRequest
from tuntun_core.adapters.reachy.production_ptt import ReachyLivePttSafetyAuthority
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.connection import (
    QualifiedSQLCipherConnection,
    _registry_snapshot,
)
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.bootstrap.live_voice import SqlGuestVoiceSessions
from tuntun_core.services.sessions.manager import SessionManager, SessionRejected
from tuntun_core.services.sessions.turn_coordinator import CoordinatorState, TurnCoordinator
from tuntun_core.services.storage_time import utc_storage
from tuntun_testing.fake_clock import FakeClock

NOW = datetime(2026, 9, 20, 12, tzinfo=UTC)
HOUSEHOLD = UUID(int=501)
DEVICE = UUID(int=502)
CONTEXT = UUID(int=504)
CEREMONY = UUID(int=505)


class FakeBudget:
    def __init__(self) -> None:
        self.requests: list[BudgetReconciliationRequest] = []

    async def reconcile_turn(self, request: BudgetReconciliationRequest) -> tuple[()]:
        self.requests.append(request)
        return ()


def emit(label: str, **values: object) -> None:
    print(json.dumps({"stage": label, **values}, sort_keys=True))


async def reproduce(engine: object) -> None:
    clock = FakeClock(NOW)
    budget = FakeBudget()
    authority = ReachyLivePttSafetyAuthority()
    coordinator = TurnCoordinator(budget=budget, reachy=authority, clock=clock)
    manager = SessionManager(coordinator)
    uow = AsyncUnitOfWorkFactory(engine)
    ended: list[UUID] = []

    async def on_end(context_id: UUID) -> None:
        ended.append(context_id)

    manager.register_session_ended_handler(on_end)
    sessions = SqlGuestVoiceSessions(
        manager=manager,
        uow_factory=uow,
        clock=clock,
        household_id=HOUSEHOLD,
        device_id=DEVICE,
        context_session_id=CONTEXT,
    )
    try:
        try:
            await manager.end_context_session(CONTEXT)
        except RuntimeError as error:
            assert str(error) == "context_session_unavailable"
            emit("context_without_turn", error=str(error))
        else:
            raise AssertionError("Unknown context unexpectedly ended")

        await sessions.open(HOUSEHOLD, CEREMONY, context_session_id=CONTEXT)
        with engine.connect() as connection:
            before = connection.exec_driver_sql(
                "SELECT state,closed_at FROM sessions WHERE id=?", (str(CONTEXT),)
            ).one()
        assert tuple(before) == ("active", None)
        assert coordinator.state is CoordinatorState.ACTIVE
        assert manager.active is not None and manager.active.turn_id == CEREMONY
        emit("opened", sql_state=before[0], coordinator_state=coordinator.state)

        clock.advance(1)
        try:
            await sessions.finish(CEREMONY)
        except PermissionError as error:
            assert str(error) == "live_voice_session_persistence_required"
            emit("finish", error_type=type(error).__name__, error=str(error))
        else:
            raise AssertionError("Unbound physical ceremony unexpectedly finished")

        await asyncio.sleep(0)
        with engine.connect() as connection:
            after = connection.exec_driver_sql(
                "SELECT state,last_activity_at,closed_at FROM sessions WHERE id=?",
                (str(CONTEXT),),
            ).one()
        blocked = coordinator.safety_blocked_record
        assert blocked is not None
        expected_failures = tuple(
            f"reachy:error:ReachyLivePttSafetyError:{attempt}" for attempt in range(1, 4)
        )
        assert blocked.failure_codes == expected_failures
        assert coordinator.state is CoordinatorState.SAFETY_BLOCKED
        assert manager.active is not None and manager.active.turn_id == CEREMONY
        assert tuple(after) == ("cancelled", utc_storage(clock.now()), utc_storage(clock.now()))
        assert ended == []
        assert manager.inflight_operation_count == 0
        assert len(budget.requests) == 1
        assert await sessions.close_context() is False
        await sessions.cancel(CEREMONY, "workflow_cancelled")
        assert manager.active is not None and manager.active.turn_id == CEREMONY
        try:
            await manager.open(HOUSEHOLD, UUID(int=506), context_session_id=UUID(int=507))
        except SessionRejected as error:
            assert error.reason == "safety_blocked"
            next_turn = error.reason
        else:
            raise AssertionError("Safety-blocked coordinator admitted another turn")

        pending = [
            task.get_name()
            for task in asyncio.all_tasks()
            if task is not asyncio.current_task() and not task.done()
        ]
        assert pending == []
        emit(
            "after_cleanup",
            sql_state=after[0],
            sql_closed_at=after[2],
            coordinator_state=coordinator.state,
            manager_retains_ceremony=manager.active.turn_id == CEREMONY,
            context_end_notifications=len(ended),
            safety_attempt_failures=blocked.failure_codes,
            budget_reconciliations=len(budget.requests),
            inflight_manager_operations=manager.inflight_operation_count,
            pending_tasks=pending,
            next_turn_rejected=next_turn,
            close_context_result=False,
        )
    finally:
        await uow.aclose()
        emit("uow_closed", worker_shutdown_complete=True)


def main() -> None:
    with TemporaryDirectory(prefix="ptt-ceremony-diagnostic-") as temporary:
        root = Path(temporary).resolve() / "private"
        root.mkdir(mode=0o700)
        path = root / "ceremony.db"
        config = Config(str(ROOT / "apps/core/alembic.ini"))
        config.attributes["sqlcipher_path"] = path
        config.attributes["sqlcipher_key"] = bytes(range(32))
        command.upgrade(config, "head")
        engine = create_sqlcipher_engine(path, bytes(range(32)))
        try:
            with engine.begin() as connection:
                assert isinstance(
                    connection.connection.driver_connection, QualifiedSQLCipherConnection
                )
                cipher = connection.exec_driver_sql("PRAGMA cipher_version").scalar_one()
                assert type(cipher) is str and cipher
                heads = sorted(
                    connection.exec_driver_sql("SELECT version_num FROM alembic_version").scalars()
                )
                assert heads == sorted(ScriptDirectory.from_config(config).get_heads())
                connection.exec_driver_sql(
                    "INSERT INTO households(id,display_label_ciphertext,timezone,created_at) "
                    "VALUES(?,?,?,?)",
                    (str(HOUSEHOLD), b"synthetic-household", "Asia/Singapore", utc_storage(NOW)),
                )
                connection.exec_driver_sql(
                    "INSERT INTO devices(id,household_id,kind,certificate_fingerprint,"
                    "signing_public_key,signing_key_id,last_sequence,paired_at) "
                    "VALUES(?,?,?,?,?,?,0,?)",
                    (
                        str(DEVICE),
                        str(HOUSEHOLD),
                        "reachy",
                        "synthetic-fingerprint",
                        b"synthetic-public-key",
                        "synthetic-key-v1",
                        utc_storage(NOW),
                    ),
                )
            emit("database", cipher_version=cipher, migration_heads=heads, qualified=True)
            asyncio.run(reproduce(engine))
        finally:
            engine.dispose()
        assert _registry_snapshot(path) is None
        emit("storage_released", registry_empty=True)
    emit("diagnostic_complete", temporary_directory_removed=True)


if __name__ == "__main__":
    main()
