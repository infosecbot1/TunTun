from __future__ import annotations

import asyncio
import importlib
import importlib.util
from collections.abc import AsyncIterator, Awaitable, Callable
from dataclasses import dataclass, replace
from datetime import datetime, timedelta, timezone
from typing import Any
from uuid import UUID, uuid4

import pytest
import pytest_asyncio
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.reachy.current_session import CurrentReachySessionChannel
from tuntun_core.adapters.reachy.session import ReachyTransportSupervisorState
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.container import build_task1_sqlcipher_uow_factory
from tuntun_core.services.privacy.authority_store import (
    PrivacyAuthorityObservation,
    PrivacyAuthorityStore,
)

from tests.identity_support import task1_test_identity_keys
from tests.integration.storage import test_production_owner_passkeys as auth
from tests.unit.api.test_owner_reachy_access_sources import sources

pytestmark = pytest.mark.asyncio
MODULE = "tuntun_core.adapters.sqlcipher.owner_reachy_access_views"


class Clock(auth._MutableClock):
    def monotonic(self) -> float:
        return self.now().timestamp()


@dataclass
class Runtime:
    engine: Any
    factory: Any
    clock: Any
    household: UUID
    context: OwnerRequestContext
    authority: Any
    sources: Any
    statements: list[str]
    rollbacks: list[None]


@pytest_asyncio.fixture
async def runtime(migrated_database: Any) -> AsyncIterator[Runtime]:
    engine = migrated_database.engine
    household, owner = auth._seed_owner_and_passkey(engine, ec.generate_private_key(ec.SECP256R1()))
    context = OwnerRequestContext(principal=auth._principal(household, owner))
    auth._seed_admin_session(engine, context.principal)
    auth._seed_webauthn_session_authority(engine, context.principal)
    clock = Clock()
    factory = build_task1_sqlcipher_uow_factory(engine, clock, task1_test_identity_keys())
    statements: list[str] = []
    rollbacks: list[None] = []

    def observe(conn: Any, cursor: Any, statement: str, params: Any, ctx: Any, many: Any) -> None:
        statements.append(statement)

    def rollback(conn: Any) -> None:
        rollbacks.append(None)

    sa.event.listen(engine, "before_cursor_execute", observe)
    sa.event.listen(engine, "rollback", rollback)
    source_bundle = sources()
    source_bundle.privacy_authority.reopen_after_verified_owner(
        source_bundle.privacy_authority.observe_closed_for_verified_owner()
    )
    try:
        yield Runtime(
            engine,
            factory,
            clock,
            household,
            context,
            auth._owner_service(factory, None, clock),
            source_bundle,
            statements,
            rollbacks,
        )
    finally:
        sa.event.remove(engine, "before_cursor_execute", observe)
        sa.event.remove(engine, "rollback", rollback)
        await factory.aclose()


def reader(rt: Runtime, **overrides: Any) -> Any:
    assert importlib.util.find_spec(MODULE) is not None, (
        "authenticated owner Reachy/access reader required"
    )
    values = dict(
        household_id=rt.household,
        async_uow_factory=rt.factory,
        clock=rt.clock,
        authority=rt.authority,
        sources=rt.sources,
    )
    values.update(overrides)
    return importlib.import_module(MODULE).OwnerReachyAccessReader(**values)


async def publish(rt: Runtime) -> None:
    await rt.sources.current_session.publish(uuid4(), object())


class TransitionAuthority:
    def __init__(
        self, delegate: Any, transition: Callable[[], Awaitable[None]], *, repeat: bool = False
    ):
        self.delegate, self.transition, self.repeat = delegate, transition, repeat
        self.calls = 0

    async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
        result = await self.delegate.require_current_in_uow(uow, context, now)
        self.calls += 1
        if self.calls == 2 or (self.repeat and self.calls > 2):
            await self.transition()
        return result


async def test_real_degraded_transport_retains_closed_privacy_and_rolls_back(
    runtime: Runtime,
) -> None:
    await publish(runtime)
    runtime.sources.supervisor.latch_disconnect_degraded(("synthetic_disconnect",))
    runtime.sources.privacy_authority.close_and_capture()
    result = await reader(runtime).reachy(runtime.context)
    assert result.state == "degraded"
    assert result.transport_ready is False
    assert result.authenticated_session_available is True
    assert result.privacy_closed is True
    assert result.observed_at == runtime.clock.now()
    assert len(runtime.rollbacks) >= 2
    assert all(
        not sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
        for sql in runtime.statements
    )
    body = result.model_dump_json()
    assert "synthetic_disconnect" not in body
    for name in ("device_id", "generation", "raw_word", "process_epoch", "session_id"):
        assert name not in body


@pytest.mark.parametrize("privacy", ["open", "closed", "absent"])
async def test_healthy_transport_preserves_privacy_knowledge(
    runtime: Runtime, privacy: str
) -> None:
    await publish(runtime)
    src = runtime.sources
    if privacy == "closed":
        src.privacy_authority.close_and_capture()
    if privacy == "absent":
        src = replace(src, privacy_authority=None)
    result = await reader(runtime, sources=src).reachy(runtime.context)
    assert (
        result.state
        == {"open": "ready", "closed": "privacy_blocked", "absent": "unavailable"}[privacy]
    )
    assert result.privacy_closed == {"open": False, "closed": True, "absent": None}[privacy]


async def test_unconfigured_and_absent_session_are_distinct(runtime: Runtime) -> None:
    absent = await reader(runtime).reachy(runtime.context)
    assert absent.transport_configured is True
    assert absent.authenticated_session_available is False
    src = replace(runtime.sources, supervisor=None, current_session=None)
    result = await reader(runtime, sources=src).reachy(runtime.context)
    assert result.state == "not_configured"
    assert result.transport_ready is result.authenticated_session_available is None
    assert result.privacy_closed is False


async def test_access_reports_exact_boundary_configuration(runtime: Runtime) -> None:
    result = await reader(runtime).access(runtime.context)
    assert result.model_dump() == dict(
        access_mode="loopback", lan_https=None, observed_at=runtime.clock.now()
    )


@pytest.mark.parametrize("transition", ["replace", "drain", "publish_absent", "withdraw_republish"])
async def test_channel_transition_retries_instead_of_inferring_absence(
    runtime: Runtime, transition: str
) -> None:
    if transition != "publish_absent":
        await publish(runtime)

    async def change() -> None:
        channel = runtime.sources.current_session
        if transition == "drain":
            await channel.begin_shutdown_drain()
        elif transition == "withdraw_republish":
            current = await channel.snapshot()
            channel.withdraw_readiness()
            await channel.publish(current.device_id, current.session)
        else:
            await channel.open_publication_generation()
            await publish(runtime)

    authority = TransitionAuthority(runtime.authority, change)
    result = await reader(runtime, authority=authority).reachy(runtime.context)
    assert result.authenticated_session_available is (transition != "drain")
    assert result.state == ("unavailable" if transition == "drain" else "ready")


async def test_privacy_reopen_raw_word_change_retries(runtime: Runtime) -> None:
    await publish(runtime)
    privacy = runtime.sources.privacy_authority
    privacy.close_and_capture()
    before = privacy.state_snapshot()

    async def reopen() -> None:
        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())

    authority = TransitionAuthority(runtime.authority, reopen)
    result = await reader(runtime, authority=authority).reachy(runtime.context)
    after = privacy.state_snapshot()
    assert before.generation == after.generation and before.raw_word != after.raw_word
    assert result.privacy_closed is False
    assert result.state == "ready"
    assert authority.calls >= 3


async def test_repeated_channel_replacement_fails_closed(runtime: Runtime) -> None:
    await publish(runtime)

    async def replace_session() -> None:
        await runtime.sources.current_session.open_publication_generation()
        await publish(runtime)

    authority = TransitionAuthority(runtime.authority, replace_session, repeat=True)
    with pytest.raises(RuntimeError, match="owner_reachy_access_unavailable"):
        await reader(runtime, authority=authority).reachy(runtime.context)


@pytest.mark.parametrize("method", ["reachy", "access"])
@pytest.mark.parametrize("damage", ["revoked", "expired", "wrong_household"])
async def test_denied_owner_never_touches_sources(
    runtime: Runtime, monkeypatch: Any, damage: str, method: str
) -> None:
    if damage == "revoked":
        with runtime.engine.begin() as conn:
            conn.exec_driver_sql(
                "UPDATE admin_sessions SET revoked_at=?", ("2026-09-05T12:00:00.000000Z",)
            )
    elif damage == "expired":
        runtime.clock.current = runtime.context.principal.idle_expires_at
    context = runtime.context
    if damage == "wrong_household":
        context = OwnerRequestContext(
            principal=context.principal.model_copy(update={"household_id": uuid4()})
        )
    touched: list[bool] = []

    async def forbidden(self: Any) -> Any:
        touched.append(True)
        raise AssertionError("source accessed before authorization")

    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", forbidden)

    def forbidden_sync(self: Any) -> Any:
        touched.append(True)
        raise AssertionError("source accessed before authorization")

    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden_sync)
    monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(forbidden_sync))
    with pytest.raises(PermissionError):
        await getattr(reader(runtime), method)(context)
    assert not touched


@pytest.mark.parametrize("bad_clock", ["naive", "non_utc", "backwards"])
async def test_invalid_clock_fails_closed(runtime: Runtime, bad_clock: str) -> None:
    now = runtime.clock.now()
    values = (
        [now, now - timedelta(seconds=1)]
        if bad_clock == "backwards"
        else [
            now.replace(tzinfo=None)
            if bad_clock == "naive"
            else now.astimezone(timezone(timedelta(hours=8)))
        ]
    )

    class Clock:
        def now(self) -> datetime:
            return values.pop(0) if len(values) > 1 else values[0]

    with pytest.raises(PermissionError):
        await reader(runtime, clock=Clock()).reachy(runtime.context)


async def test_expiry_during_terminal_rollback_is_denied(
    runtime: Runtime, monkeypatch: Any
) -> None:
    original, calls = AsyncUnitOfWork.rollback, 0

    async def rollback(self: Any) -> None:
        nonlocal calls
        await original(self)
        calls += 1
        if calls == 2:
            runtime.clock.current = runtime.context.principal.idle_expires_at

    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
    with pytest.raises(PermissionError):
        await reader(runtime).reachy(runtime.context)


async def test_cancellation_is_not_unknown_status(runtime: Runtime, monkeypatch: Any) -> None:
    async def cancelled(self: Any) -> Any:
        raise asyncio.CancelledError

    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", cancelled)
    with pytest.raises(asyncio.CancelledError):
        await reader(runtime).reachy(runtime.context)


@pytest.mark.parametrize("source", ["session", "privacy", "supervisor"])
async def test_source_errors_become_unknown_never_absent_or_ready(
    runtime: Runtime, monkeypatch: Any, source: str
) -> None:
    await publish(runtime)

    def unavailable(self: Any) -> Any:
        raise RuntimeError("private adapter details")

    async def unavailable_async(self: Any) -> Any:
        unavailable(self)

    if source == "session":
        monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", unavailable_async)
    elif source == "privacy":
        monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", unavailable)
    else:
        monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(unavailable))
    result = await reader(runtime).reachy(runtime.context)
    assert result.state == "unavailable"
    field = {
        "session": "authenticated_session_available",
        "privacy": "privacy_closed",
        "supervisor": "transport_ready",
    }[source]
    assert getattr(result, field) is None
    assert "private adapter details" not in result.model_dump_json()


@pytest.mark.parametrize("source", ["session", "privacy", "supervisor"])
async def test_malformed_source_representation_fails_read(
    runtime: Runtime, monkeypatch: Any, source: str
) -> None:
    await publish(runtime)
    if source == "session":

        async def malformed(self: Any) -> Any:
            return object()

        monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", malformed)
    elif source == "privacy":
        monkeypatch.setattr(
            PrivacyAuthorityStore,
            "state_snapshot",
            lambda self: PrivacyAuthorityObservation(uuid4(), 1, 1, 0),
        )
    else:
        monkeypatch.setattr(ReachyTransportSupervisorState, "ready", property(lambda self: 1))
    with pytest.raises((RuntimeError, TypeError, ValueError)):
        await reader(runtime).reachy(runtime.context)


async def test_no_profile_decryption_or_transaction_held_across_channel_reads(
    runtime: Runtime, monkeypatch: Any
) -> None:
    await publish(runtime)
    original_snapshot = CurrentReachySessionChannel.snapshot
    original_revalidate = CurrentReachySessionChannel.revalidate
    active: set[int] = set()

    def begin(conn: Any) -> None:
        active.add(id(conn))

    def end(conn: Any) -> None:
        active.discard(id(conn))

    async def snapshot(self: Any) -> Any:
        assert not active, "SQL transaction spans channel lock await"
        return await original_snapshot(self)

    async def revalidate(self: Any, token: Any) -> Any:
        assert not active, "SQL transaction spans channel lock await"
        return await original_revalidate(self, token)

    def decrypt(*args: Any, **kwargs: Any) -> Any:
        raise AssertionError("status read must not decrypt identity bodies")

    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", snapshot)
    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", revalidate)
    monkeypatch.setattr(ProfileCrypto, "open_display_label", decrypt)
    sa.event.listen(runtime.engine, "begin", begin)
    sa.event.listen(runtime.engine, "rollback", end)
    try:
        assert (await reader(runtime).reachy(runtime.context)).state == "ready"
        assert (await reader(runtime).access(runtime.context)).access_mode == "loopback"
    finally:
        sa.event.remove(runtime.engine, "begin", begin)
        sa.event.remove(runtime.engine, "rollback", end)


async def test_repeated_privacy_close_reopen_fails_closed(runtime: Runtime) -> None:
    await publish(runtime)
    privacy = runtime.sources.privacy_authority

    async def cycle() -> None:
        privacy.close_and_capture()
        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())

    with pytest.raises(RuntimeError, match="owner_reachy_access_unavailable"):
        await reader(
            runtime, authority=TransitionAuthority(runtime.authority, cycle, repeat=True)
        ).reachy(runtime.context)


async def test_supervisor_change_retries_and_preserves_closed_privacy(runtime: Runtime) -> None:
    await publish(runtime)
    runtime.sources.privacy_authority.close_and_capture()

    async def degrade() -> None:
        runtime.sources.supervisor.latch_disconnect_degraded(("synthetic",))

    result = await reader(
        runtime, authority=TransitionAuthority(runtime.authority, degrade)
    ).reachy(runtime.context)
    assert result.state == "degraded" and result.privacy_closed is True


async def test_terminal_authority_denial_is_not_converted_to_unknown(runtime: Runtime) -> None:
    class DenyTerminal:
        calls = 0

        async def require_current_in_uow(self, uow: Any, context: Any, now: datetime) -> Any:
            result = await runtime.authority.require_current_in_uow(uow, context, now)
            self.calls += 1
            if self.calls == 2:
                raise PermissionError("synthetic terminal revocation")
            return result

    with pytest.raises(PermissionError):
        await reader(runtime, authority=DenyTerminal()).reachy(runtime.context)


async def test_unknown_revalidation_failure_never_proves_absence(
    runtime: Runtime, monkeypatch: Any
) -> None:
    await publish(runtime)

    async def unavailable(self: Any, token: Any) -> Any:
        raise RuntimeError("synthetic lock failure")

    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", unavailable)
    result = await reader(runtime).reachy(runtime.context)
    assert result.state == "unavailable"
    assert result.authenticated_session_available is None


@pytest.mark.parametrize("time_change", ["expiry", "backwards", "non_utc"])
async def test_final_session_await_rechecks_time(
    runtime: Runtime, monkeypatch: Any, time_change: str
) -> None:
    await publish(runtime)
    original = CurrentReachySessionChannel.revalidate

    async def retime(self: Any, token: Any) -> Any:
        result = await original(self, token)
        if time_change == "expiry":
            runtime.clock.current = runtime.context.principal.idle_expires_at
        elif time_change == "backwards":
            runtime.clock.current -= timedelta(seconds=1)
        else:
            runtime.clock.current = runtime.clock.current.astimezone(timezone(timedelta(hours=8)))
        return result

    monkeypatch.setattr(CurrentReachySessionChannel, "revalidate", retime)
    with pytest.raises(PermissionError):
        await reader(runtime).reachy(runtime.context)


@pytest.mark.parametrize("method", ["reachy", "access"])
async def test_malformed_context_is_denied_before_sql_or_sources(
    runtime: Runtime, method: str
) -> None:
    malformed = OwnerRequestContext(
        principal=runtime.context.principal.model_copy(
            update={
                "owner_generation": True,
            }
        )
    )
    runtime.statements.clear()
    with pytest.raises((ValueError, TypeError)):
        await getattr(reader(runtime), method)(malformed)
    assert runtime.statements == []


async def test_persisted_revocation_after_snapshot_is_denied(
    runtime: Runtime, monkeypatch: Any
) -> None:
    await publish(runtime)
    original = CurrentReachySessionChannel.snapshot

    async def revoke(self: Any) -> Any:
        token = await original(self)
        with runtime.engine.begin() as conn:
            conn.exec_driver_sql("UPDATE current_owner_authority SET owner_generation=2")
        return token

    monkeypatch.setattr(CurrentReachySessionChannel, "snapshot", revoke)
    with pytest.raises(PermissionError):
        await reader(runtime).reachy(runtime.context)
