# owner-offline-readiness incremental review task-4b-v1

Base and HEAD: f779ee813929fdcf142d4adc681d2704c83f3a09; no commits.
Dirty files compared with captured baseline; clean files with HEAD; new files with empty.

## apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py
index e69de29..be6dab0 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/apps/core/src/tuntun_core/adapters/sqlcipher/owner_offline_views.py
@@ -0,0 +1,197 @@
+"""Owner-authorized projection of retained, noncapturing ASR observations."""
+
+from __future__ import annotations
+
+from datetime import UTC, datetime, timedelta
+from threading import Lock
+from uuid import UUID
+
+from tuntun_contracts.policy import AdminSessionPrincipal
+from tuntun_contracts.ports import ClockPort
+from tuntun_core.api.operational_dtos import OFFLINE_PROMPT_TEST_REGISTRY
+from tuntun_core.api.operational_read_dtos import OwnerOfflineStatusView
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+from tuntun_core.bootstrap.owner_offline_sources import OwnerOfflineReadSources
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityObservation
+from tuntun_privacy_atomic import decode_word
+
+from .async_unit_of_work import AsyncUnitOfWorkFactory
+from .owner_provider_budget_views import OwnerMetadataAuthority
+
+_UNAVAILABLE = "owner_offline_read_unavailable"
+
+
+def _utc(value: datetime) -> datetime:
+    if type(value) is not datetime or value.utcoffset() != timedelta(0):
+        raise PermissionError(_UNAVAILABLE)
+    return value.astimezone(UTC)
+
+
+class OwnerOfflineReader:
+    def __init__(
+        self,
+        *,
+        household_id: UUID,
+        async_uow_factory: AsyncUnitOfWorkFactory,
+        clock: ClockPort,
+        authority: OwnerMetadataAuthority,
+        sources: OwnerOfflineReadSources,
+    ) -> None:
+        if (
+            type(household_id) is not UUID
+            or household_id.int == 0
+            or type(async_uow_factory) is not AsyncUnitOfWorkFactory
+            or not callable(getattr(clock, "now", None))
+            or not callable(getattr(authority, "require_current_in_uow", None))
+            or type(sources) is not OwnerOfflineReadSources
+        ):
+            raise TypeError("owner offline read composition is incomplete")
+        sources.__post_init__()
+        self._household_id = household_id
+        self._factory = async_uow_factory
+        self._clock = clock
+        self._authority = authority
+        self._sources = sources
+        self._boundary = sources.boundary
+        self._lifecycle = sources.lifecycle
+        self._privacy = sources.privacy_authority
+
+    def _context(self, context: OwnerRequestContext) -> None:
+        if (
+            type(context) is not OwnerRequestContext
+            or type(context.principal) is not AdminSessionPrincipal
+        ):
+            raise TypeError("owner offline read requires exact context")
+        principal = context.principal
+        if set(principal.__dict__) != set(AdminSessionPrincipal.model_fields):
+            raise TypeError("owner offline read requires exact principal fields")
+        AdminSessionPrincipal.model_validate(dict(principal.__dict__), strict=True)
+        OwnerRequestContext(
+            principal=principal, lan_origin_generation=context.lan_origin_generation
+        )
+        if any(
+            type(value) is not UUID or value.int == 0
+            for value in (
+                principal.household_id,
+                principal.subject_id,
+                principal.admin_session_id,
+            )
+        ) or any(
+            type(value) is not int or value < 1
+            for value in (
+                principal.owner_generation,
+                principal.profile_version,
+                principal.session_version,
+            )
+        ):
+            raise TypeError("owner offline read requires exact principal values")
+        for value in (
+            principal.authenticated_at,
+            principal.idle_expires_at,
+            principal.absolute_expires_at,
+        ):
+            _utc(value)
+        if principal.household_id != self._household_id or principal.access_mode != "loopback":
+            raise PermissionError(_UNAVAILABLE)
+
+    def _tick(self, context: OwnerRequestContext, previous: datetime | None) -> datetime:
+        now = _utc(self._clock.now())
+        principal = context.principal
+        if (previous is not None and now < previous) or not (
+            principal.authenticated_at
+            <= now
+            < min(principal.idle_expires_at, principal.absolute_expires_at)
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        return now
+
+    async def _authorize(self, context: OwnerRequestContext, previous: datetime) -> datetime:
+        async with self._factory() as uow:
+            # Sample after acquiring serialized SQL ownership, not before its await.
+            now = self._tick(context, previous)
+            current = await self._authority.require_current_in_uow(uow, context, now)
+            if type(current) is not OwnerRequestContext or current != context:
+                raise PermissionError(_UNAVAILABLE)
+            await uow.rollback()
+        return self._tick(context, now)
+
+    def _require_sources(self) -> None:
+        self._sources.__post_init__()
+        if (
+            self._sources.boundary is not self._boundary
+            or self._sources.lifecycle is not self._lifecycle
+            or self._sources.privacy_authority is not self._privacy
+        ):
+            raise PermissionError(_UNAVAILABLE)
+
+    def _privacy_observation(self) -> PrivacyAuthorityObservation | None:
+        if self._privacy is None:
+            return None
+        try:
+            observation = self._privacy.state_snapshot()
+        except Exception:
+            return None
+        if (
+            type(observation) is not PrivacyAuthorityObservation
+            or type(observation.process_epoch) is not UUID
+            or observation.process_epoch.int == 0
+            or type(observation.closed) is not bool
+            or type(observation.generation) is not int
+            or observation.generation < 1
+            or type(observation.raw_word) is not int
+        ):
+            raise PermissionError(_UNAVAILABLE)
+        try:
+            closed, _, generation = decode_word(observation.raw_word)
+        except ValueError:
+            raise PermissionError(_UNAVAILABLE) from None
+        if closed != observation.closed or generation != observation.generation:
+            raise PermissionError(_UNAVAILABLE)
+        return observation
+
+    async def offline(self, context: OwnerRequestContext) -> OwnerOfflineReadResult:
+        self._context(context)
+        previous = await self._authorize(context, self._tick(context, None))
+        self._require_sources()
+        token = self._lifecycle.snapshot()
+        privacy = self._privacy_observation()
+        previous = await self._authorize(context, previous)
+
+        def validate_observation() -> datetime:
+            self._context(context)
+            self._require_sources()
+            now = self._tick(context, previous)
+            self._lifecycle.revalidate(token)
+            if self._privacy_observation() != privacy:
+                raise PermissionError(_UNAVAILABLE)
+            return self._tick(context, now)
+
+        previous = validate_observation()
+        consumed = False
+        claim = Lock()
+
+        def finalize() -> OwnerOfflineStatusView:
+            nonlocal consumed
+            with claim:
+                if consumed:
+                    raise PermissionError(_UNAVAILABLE)
+                consumed = True
+            observed_at = validate_observation()
+            closed = None if privacy is None else privacy.closed
+            available = token.state == "ready" and closed is not None
+            return OwnerOfflineStatusView(
+                state=("privacy_blocked" if closed else "ready") if available else "unavailable",
+                initialization_state=token.state,
+                offline_asr_available=available,
+                privacy_closed=closed,
+                asr_observed_at=token.asr_observed_at,
+                observed_at=observed_at,
+                prompt_catalog_version="guest-1",
+                prompt_tests=OFFLINE_PROMPT_TEST_REGISTRY,
+            )
+
+        return OwnerOfflineReadResult(finalize=finalize)
+
+
+__all__ = ["OwnerOfflineReader"]

## tests/integration/storage/test_owner_offline_views.py

diff --git a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_offline_views.py b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_offline_views.py
index e69de29..78b4619 100644
--- a/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/.superpowers/sdd/owner-offline-readiness-review-before/tests/integration/storage/test_owner_offline_views.py
+++ b/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition/tests/integration/storage/test_owner_offline_views.py
@@ -0,0 +1,403 @@
+from __future__ import annotations
+
+import asyncio
+import importlib
+import importlib.util
+import threading
+from collections.abc import AsyncIterator
+from contextlib import asynccontextmanager
+from dataclasses import replace
+from datetime import timedelta, timezone
+from typing import Any
+from uuid import UUID, uuid4
+
+import pytest
+import sqlalchemy as sa
+from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
+from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
+from tuntun_core.api.operational_dtos import OFFLINE_PROMPT_TEST_REGISTRY
+from tuntun_core.api.owner_auth import OwnerRequestContext
+from tuntun_core.api.owner_offline_read import OwnerOfflineReadResult
+from tuntun_core.offline.local_asr import LocalAsrRecognizer
+from tuntun_core.offline.readiness import OfflineAsrStatusLifecycle
+from tuntun_core.services.privacy.authority_store import PrivacyAuthorityStore
+
+from tests.integration.storage import test_owner_reachy_access_views as support
+from tests.unit.api.test_owner_offline_sources import sources
+
+pytestmark = pytest.mark.asyncio
+runtime = support.runtime
+MODULE = "tuntun_core.adapters.sqlcipher.owner_offline_views"
+
+
+def source(rt: support.Runtime, **overrides: Any) -> Any:
+    values = dict(
+        boundary=rt.sources.boundary,
+        lifecycle=OfflineAsrStatusLifecycle(rt.clock),
+        privacy_authority=rt.sources.privacy_authority,
+    )
+    values.update(overrides)
+    return sources(**values)
+
+
+def reader(rt: support.Runtime, src: Any, **overrides: Any) -> Any:
+    assert importlib.util.find_spec(MODULE) is not None, "real owner offline reader required"
+    values = dict(
+        household_id=rt.household,
+        async_uow_factory=rt.factory,
+        clock=rt.clock,
+        authority=rt.authority,
+        sources=src,
+    )
+    values.update(overrides)
+    return importlib.import_module(MODULE).OwnerOfflineReader(**values)
+
+
+@asynccontextmanager
+async def state_source(
+    rt: support.Runtime, monkeypatch: pytest.MonkeyPatch, state: str
+) -> AsyncIterator[Any]:
+    src = source(rt)
+    lifecycle = src.lifecycle
+    release = threading.Event()
+    entered = asyncio.Event()
+    loop = asyncio.get_running_loop()
+
+    def inspect(self: Any) -> bool:
+        loop.call_soon_threadsafe(entered.set)
+        if state == "checking" and not release.wait(5):
+            raise AssertionError("synthetic probe was not released")
+        if state == "unavailable":
+            raise RuntimeError("private synthetic initialization failure")
+        return True
+
+    def forbidden(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("native activation/audio not permitted")
+
+    class Registry:
+        require_activated = forbidden
+
+    monkeypatch.setattr(LocalAsrRecognizer, "inspect_readiness", inspect)
+    try:
+        if state in {"unverified", "stale"}:
+            lifecycle.bind(object())
+            if state == "stale":
+                rt.clock.current += timedelta(seconds=300)
+        elif state == "stopped":
+            await lifecycle.stop()
+        elif state != "not_configured":
+            lifecycle.bind(LocalAsrRecognizer(Registry(), forbidden))
+            await lifecycle.start()
+            await asyncio.wait_for(entered.wait(), 2)
+            async with asyncio.timeout(2):
+                while lifecycle.snapshot().state != state:
+                    await asyncio.sleep(0)
+        assert lifecycle.snapshot().state == state
+        yield src
+    finally:
+        release.set()
+        await lifecycle.stop()
+
+
+@pytest.mark.parametrize(
+    "state",
+    ["not_configured", "unverified", "checking", "ready", "unavailable", "stale", "stopped"],
+)
+@pytest.mark.parametrize("privacy", [False, True, None])
+async def test_real_lifecycle_state_privacy_matrix_and_rollback_only(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, state: str, privacy: bool | None
+) -> None:
+    async with state_source(runtime, monkeypatch, state) as src:
+        if privacy is None:
+            src = replace(src, privacy_authority=None)
+        elif privacy:
+            src.privacy_authority.close_and_capture()
+        original = src.lifecycle.snapshot()
+        pending = await reader(runtime, src).offline(runtime.context)
+        assert type(pending) is OwnerOfflineReadResult
+        runtime.clock.current += timedelta(seconds=1)
+        result = pending.finalize()
+        available = state == "ready" and privacy is not None
+        assert result.initialization_state == state
+        assert result.offline_asr_available is available
+        assert result.privacy_closed is privacy
+        assert result.state == (
+            ("privacy_blocked" if privacy else "ready") if available else "unavailable"
+        )
+        assert result.asr_observed_at == original.asr_observed_at
+        assert result.observed_at == runtime.clock.now()
+        assert result.prompt_tests == OFFLINE_PROMPT_TEST_REGISTRY
+        assert len(runtime.rollbacks) >= 2
+        assert all(
+            not sql.lstrip().upper().startswith(("INSERT", "UPDATE", "DELETE", "REPLACE"))
+            for sql in runtime.statements
+        )
+        assert repr(pending) == "OwnerOfflineReadResult()"
+        for private in ("generation", "raw_word", "process_epoch", "synthetic", "session_id"):
+            assert private not in result.model_dump_json()
+        with pytest.raises((PermissionError, RuntimeError)):
+            pending.finalize()
+
+
+@pytest.mark.parametrize("damage", ["revoked", "expired", "wrong_household", "malformed"])
+async def test_denied_owner_never_observes_sources(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, damage: str
+) -> None:
+    src = source(runtime)
+    context: Any = runtime.context
+    if damage == "revoked":
+        with runtime.engine.begin() as conn:
+            conn.exec_driver_sql(
+                "UPDATE admin_sessions SET revoked_at=?", ("2026-09-05T12:00:00.000000Z",)
+            )
+    elif damage == "expired":
+        runtime.clock.current = context.principal.idle_expires_at
+    elif damage == "wrong_household":
+        context = OwnerRequestContext(
+            principal=context.principal.model_copy(update={"household_id": uuid4()})
+        )
+    else:
+        context = object()
+    touched: list[None] = []
+
+    def forbidden(*args: Any) -> Any:
+        touched.append(None)
+        raise AssertionError("source touched without owner authority")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "snapshot", forbidden)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", forbidden)
+    with pytest.raises((PermissionError, TypeError)):
+        await reader(runtime, src).offline(context)
+    assert not touched
+
+
+@pytest.mark.parametrize(
+    "change",
+    ["rebind", "stop", "expiry", "privacy_cycle", "privacy_epoch", "session_expiry", "backwards"],
+)
+async def test_finalizer_revalidates_after_terminal_await_and_consumes_failed_attempt(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, change: str
+) -> None:
+    async with state_source(runtime, monkeypatch, "ready") as src:
+        pending = await reader(runtime, src).offline(runtime.context)
+        if change == "rebind":
+            src.lifecycle.bind(object())
+        elif change == "stop":
+            await src.lifecycle.stop()
+        elif change == "expiry":
+            runtime.clock.current += timedelta(seconds=300)
+        elif change == "privacy_cycle":
+            src.privacy_authority.close_and_capture()
+            src.privacy_authority.reopen_after_verified_owner(
+                src.privacy_authority.observe_closed_for_verified_owner()
+            )
+        elif change == "privacy_epoch":
+            previous = src.privacy_authority.state_snapshot()
+            monkeypatch.setattr(
+                PrivacyAuthorityStore,
+                "state_snapshot",
+                lambda self: replace(previous, process_epoch=uuid4()),
+            )
+        elif change == "session_expiry":
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+        else:
+            runtime.clock.current -= timedelta(seconds=1)
+        with pytest.raises((PermissionError, RuntimeError, ValueError)):
+            pending.finalize()
+        calls: list[None] = []
+
+        def forbidden(*args: Any) -> Any:
+            calls.append(None)
+            raise AssertionError("failed finalizer must already be consumed")
+
+        monkeypatch.setattr(OfflineAsrStatusLifecycle, "revalidate", forbidden)
+        with pytest.raises((PermissionError, RuntimeError)):
+            pending.finalize()
+        assert not calls
+
+
+@pytest.mark.parametrize("transition", ["binding", "privacy", "expiry"])
+async def test_change_during_second_sql_authorization_denies_envelope(
+    runtime: support.Runtime, transition: str
+) -> None:
+    src = source(runtime)
+
+    async def change() -> None:
+        if transition == "binding":
+            src.lifecycle.bind(object())
+        elif transition == "privacy":
+            src.privacy_authority.close_and_capture()
+        else:
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+
+    authority = support.TransitionAuthority(runtime.authority, change)
+    with pytest.raises((PermissionError, RuntimeError)):
+        await reader(runtime, src, authority=authority).offline(runtime.context)
+
+
+async def test_unknown_privacy_is_retained_only_while_stably_unknown(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    real_snapshot = PrivacyAuthorityStore.state_snapshot
+
+    def unavailable(self: Any) -> Any:
+        raise RuntimeError("private adapter details")
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", unavailable)
+    first = await reader(runtime, src).offline(runtime.context)
+    assert first.finalize().privacy_closed is None
+    second = await reader(runtime, src).offline(runtime.context)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", real_snapshot)
+    with pytest.raises((PermissionError, RuntimeError)):
+        second.finalize()
+
+
+async def test_malformed_privacy_denies_and_cancellation_propagates(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", lambda self: object())
+    with pytest.raises((PermissionError, RuntimeError, TypeError)):
+        await reader(runtime, src).offline(runtime.context)
+
+    def cancelled(self: Any) -> Any:
+        raise asyncio.CancelledError
+
+    monkeypatch.setattr(PrivacyAuthorityStore, "state_snapshot", cancelled)
+    with pytest.raises(asyncio.CancelledError):
+        await reader(runtime, src).offline(runtime.context)
+
+
+async def test_get_does_not_start_or_bind_worker_or_recognize(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+
+    def forbidden(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("GET attempted initialization or recognition work")
+
+    for method in ("start", "bind"):
+        monkeypatch.setattr(OfflineAsrStatusLifecycle, method, forbidden)
+    for method in ("inspect_readiness", "recognize"):
+        monkeypatch.setattr(LocalAsrRecognizer, method, forbidden)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "_run", forbidden)
+    pending = await reader(runtime, src).offline(runtime.context)
+    assert pending.finalize().initialization_state == "not_configured"
+
+
+@pytest.mark.parametrize(
+    ("field", "value"),
+    [
+        ("process_epoch", UUID(int=0)),
+        ("closed", 0),
+        ("generation", 0),
+        ("raw_word", True),
+        ("closed", True),
+    ],
+)
+async def test_malformed_privacy_fields_are_not_unknown(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch, field: str, value: Any
+) -> None:
+    src = source(runtime)
+    valid = src.privacy_authority.state_snapshot()
+    monkeypatch.setattr(
+        PrivacyAuthorityStore, "state_snapshot", lambda self: replace(valid, **{field: value})
+    )
+    with pytest.raises((PermissionError, RuntimeError, TypeError)):
+        await reader(runtime, src).offline(runtime.context)
+
+
+@pytest.mark.parametrize("field", ["boundary", "lifecycle", "privacy_authority"])
+async def test_exact_source_replacement_after_capture_is_denied(
+    runtime: support.Runtime, field: str
+) -> None:
+    src = source(runtime)
+    pending = await reader(runtime, src).offline(runtime.context)
+    replacement = {
+        "boundary": replace(src.boundary),
+        "lifecycle": OfflineAsrStatusLifecycle(runtime.clock),
+        "privacy_authority": PrivacyAuthorityStore(uuid4()),
+    }[field]
+    object.__setattr__(src, field, replacement)
+    with pytest.raises(PermissionError):
+        pending.finalize()
+
+
+@pytest.mark.parametrize("bad_clock", ["naive", "non_utc", "backwards"])
+async def test_invalid_clock_denies_before_projection(
+    runtime: support.Runtime, bad_clock: str
+) -> None:
+    src = source(runtime)
+    now = runtime.clock.now()
+    values = (
+        [now, now - timedelta(seconds=1)]
+        if bad_clock == "backwards"
+        else [
+            now.replace(tzinfo=None)
+            if bad_clock == "naive"
+            else now.astimezone(timezone(timedelta(hours=8)))
+        ]
+    )
+
+    class Clock:
+        def now(self) -> Any:
+            return values.pop(0) if len(values) > 1 else values[0]
+
+    with pytest.raises(PermissionError):
+        await reader(runtime, src, clock=Clock()).offline(runtime.context)
+
+
+async def test_session_expiry_during_terminal_rollback_denies_envelope(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    original, count = AsyncUnitOfWork.rollback, 0
+
+    async def rollback(self: Any) -> None:
+        nonlocal count
+        await original(self)
+        count += 1
+        if count == 2:
+            runtime.clock.current = runtime.context.principal.idle_expires_at
+
+    monkeypatch.setattr(AsyncUnitOfWork, "rollback", rollback)
+    with pytest.raises(PermissionError):
+        await reader(runtime, src).offline(runtime.context)
+
+
+async def test_observations_and_finalizer_never_hold_sql_or_decrypt_profile(
+    runtime: support.Runtime, monkeypatch: pytest.MonkeyPatch
+) -> None:
+    src = source(runtime)
+    active: set[int] = set()
+    snapshot, revalidate = OfflineAsrStatusLifecycle.snapshot, OfflineAsrStatusLifecycle.revalidate
+
+    def begin(connection: Any) -> None:
+        active.add(id(connection))
+
+    def end(connection: Any) -> None:
+        active.discard(id(connection))
+
+    def observe(self: Any) -> Any:
+        assert not active, "SQL transaction spans lifecycle observation"
+        return snapshot(self)
+
+    def validate(self: Any, token: Any) -> None:
+        assert not active, "SQL transaction spans lifecycle revalidation"
+        revalidate(self, token)
+
+    def forbidden(*args: Any, **kwargs: Any) -> Any:
+        raise AssertionError("status projection must not decrypt identity content")
+
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "snapshot", observe)
+    monkeypatch.setattr(OfflineAsrStatusLifecycle, "revalidate", validate)
+    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
+    sa.event.listen(runtime.engine, "begin", begin)
+    sa.event.listen(runtime.engine, "rollback", end)
+    try:
+        pending = await reader(runtime, src).offline(runtime.context)
+        assert pending.finalize().initialization_state == "not_configured"
+    finally:
+        sa.event.remove(runtime.engine, "begin", begin)
+        sa.event.remove(runtime.engine, "rollback", end)
