from __future__ import annotations

import asyncio
import threading
from contextlib import asynccontextmanager
from copy import copy
from dataclasses import dataclass
from datetime import timedelta, timezone
from typing import Any
from uuid import UUID

import pytest
import sqlalchemy as sa
from cryptography.hazmat.primitives.asymmetric import ec
from tuntun_core.adapters.sqlcipher.async_unit_of_work import (
    AsyncUnitOfWork,
    AsyncUnitOfWorkFactory,
)
from tuntun_core.adapters.sqlcipher.owner_privacy_views import OwnerPrivacyReader
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.unit_of_work import UnitOfWork
from tuntun_core.api.middleware import OwnerApiBoundaryConfig
from tuntun_core.api.owner_auth import OwnerRequestContext
from tuntun_core.bootstrap.owner_privacy_sources import OwnerPrivacyReadSources
from tuntun_core.services.auth.owner_passkeys import ProductionOwnerPasskeyAuthService
from tuntun_core.services.budget.catalog import PriceCatalog, PriceRecord
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.storage_time import utc_storage

from tests.integration.storage import test_production_owner_passkeys as auth

pytestmark = pytest.mark.asyncio


class Clock:
    current = auth._NOW

    def now(self):
        return self.current

    def monotonic(self):
        return 0.0


@dataclass
class Runtime:
    factory: Any
    clock: Any
    production: Any
    authority: Any
    sources: Any
    context: Any
    reader: Any


@asynccontextmanager
async def runtime(database, tmp_path):
    from tests.integration.privacy.test_runtime_observation_composition import _build_container

    clock = Clock()
    household, subject = auth._seed_owner_and_passkey(
        database.engine, ec.generate_private_key(ec.SECP256R1())
    )
    principal = auth._principal(household, subject)
    auth._seed_admin_session(database.engine, principal)
    auth._seed_webauthn_session_authority(database.engine, principal)
    # Production installs the actual identity/auth repository facades on this one factory.
    factory = AsyncUnitOfWorkFactory(database.engine)
    production = None
    try:
        production, _ = _build_container(
            tmp_path,
            factory,
            clock,
            PriceCatalog(
                prices=(
                    PriceRecord(
                        provider="openai",
                        model="gpt-5.6-sol",
                        category="llm",
                        native_currency="USD",
                        input_micro_usd_per_million=1,
                        output_micro_usd_per_million=1,
                        audio_micro_usd_per_minute=0,
                        web_search_micro_usd_per_call=0,
                        primary_accounting_basis="provider_reported_exact",
                        missing_evidence_policy="freeze_unknown_overage",
                        pricing_version="test-v1",
                        effective_at=auth._NOW - timedelta(days=1),
                        expires_at=auth._NOW + timedelta(days=1),
                        source_url="https://example.invalid/synthetic",
                        source_sha256="d" * 64,
                    ),
                ),
                fx=None,
            ),
            BudgetEvidenceService(b"b" * 32, "privacy-reader-test", clock),
            enabled=True,
        )
        authority = auth._owner_service(factory, None, clock)
        boundary = OwnerApiBoundaryConfig(
            access_mode="loopback",
            allowed_host="127.0.0.1:8787",
            allowed_origin="http://127.0.0.1:8787",
        )
        sources = OwnerPrivacyReadSources.from_production(production, boundary)
        context = OwnerRequestContext(principal=principal)
        reader = OwnerPrivacyReader(
            household_id=household,
            async_uow_factory=factory,
            clock=clock,
            authority=authority,
            sources=sources,
        )
        yield Runtime(factory, clock, production, authority, sources, context, reader)
    finally:
        try:
            if production is not None:
                production.core_process_lease.release_after_shutdown()
        finally:
            await factory.aclose()


def extra_owner(database, *, eligible=True, future=False, revoked=False):
    household, subject = UUID(int=801), UUID(int=802)
    now = utc_storage(auth._NOW)
    changed = utc_storage(auth._NOW + timedelta(days=1)) if future else now
    with database.engine.begin() as tx:
        tx.exec_driver_sql(
            "INSERT INTO households(id,display_label_ciphertext,timezone,created_at)"
            " VALUES(?,?,?,?)",
            (str(household), b"synthetic", "Asia/Singapore", now),
        )
        tx.exec_driver_sql(
            "INSERT INTO subjects(id,household_id,guardian_id,guardian_generation,profile_class,"
            "encrypted_display_label,encrypted_persona_traits,current_consent_receipt_ids,active,"
            "authority_generation,version,next_reenrollment_reminder_at,created_at,updated_at,revoked_at)"
            " VALUES(?,?,NULL,0,'owner',?,NULL,?, ?,1,1,NULL,?,?,?)",
            (
                str(subject),
                str(household),
                b"synthetic",
                b"[]",
                int(eligible and not revoked),
                now,
                now,
                now if revoked else None,
            ),
        )
        tx.exec_driver_sql(
            "INSERT INTO current_owner_authority"
            "(household_id,subject_id,owner_generation,changed_at)"
            " VALUES(?,?,1,?)",
            (str(household), str(subject), changed),
        )


async def test_real_auth_preparation_is_not_publication(migrated_database, tmp_path):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        with pytest.raises(PermissionError):
            pending.finalize()
        with pytest.raises(PermissionError):
            await pending.revalidate()


async def test_second_eligible_owner_after_preparation_denies_publication(
    migrated_database, tmp_path
):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        extra_owner(migrated_database)
        with pytest.raises(PermissionError):
            await pending.revalidate()
        with pytest.raises(PermissionError):
            pending.finalize()


async def test_read_only_real_authority_and_single_use_success(
    migrated_database, tmp_path, monkeypatch
):
    async with runtime(migrated_database, tmp_path) as rt:
        statements = []

        def record(conn, cursor, statement, parameters, context, executemany):
            statements.append(statement.lstrip().upper())

        def forbidden(*args, **kwargs):
            raise AssertionError("reader must not commit or decrypt profiles")

        monkeypatch.setattr(AsyncUnitOfWork, "commit", forbidden)
        monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
        monkeypatch.setattr(ProfileCrypto, "open_traits", forbidden)
        sa.event.listen(migrated_database.engine, "before_cursor_execute", record)
        try:
            pending = await rt.reader.privacy(rt.context)
            await pending.revalidate()
            assert rt.factory._active_owner is None
            view = pending.finalize()
            assert view.state == "degraded_local_blocked"
            assert len(view.privacy_effects) == 7
            assert view.updated_at == rt.sources.snapshot().observed_at
            with pytest.raises(PermissionError):
                pending.finalize()
            with pytest.raises(PermissionError):
                await pending.revalidate()
        finally:
            sa.event.remove(migrated_database.engine, "before_cursor_execute", record)
        assert statements and any(s.startswith("SELECT") for s in statements)
        assert not any(s.startswith(("INSERT", "UPDATE", "DELETE", "COMMIT")) for s in statements)


@pytest.mark.parametrize("kind", ["future", "inactive", "revoked"])
async def test_ineligible_extra_owner_preserves_existing_eligibility(
    migrated_database, tmp_path, kind
):
    async with runtime(migrated_database, tmp_path) as rt:
        extra_owner(
            migrated_database,
            future=kind == "future",
            eligible=kind != "inactive",
            revoked=kind == "revoked",
        )
        pending = await rt.reader.privacy(rt.context)
        await pending.revalidate()
        assert pending.finalize().local_authority_closed


@pytest.mark.parametrize(
    "change", ["zero", "foreign_only", "generation", "profile", "session", "credential"]
)
async def test_actual_authority_revocation_between_phases(migrated_database, tmp_path, change):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        if change == "foreign_only":
            extra_owner(migrated_database)
        sql = {
            "zero": "DELETE FROM current_owner_authority",
            "foreign_only": "DELETE FROM current_owner_authority WHERE household_id=?",
            "generation": "UPDATE current_owner_authority SET owner_generation=2",
            "profile": "UPDATE subjects SET version=2",
            "session": "UPDATE admin_sessions SET revoked_at='2026-09-05T12:00:00.000000Z'",
            "credential": (
                "UPDATE webauthn_credentials SET revoked_at='2026-09-05T12:00:00.000000Z'"
            ),
        }[change]
        with migrated_database.engine.begin() as tx:
            tx.exec_driver_sql(
                sql, (str(rt.context.principal.household_id),) if change == "foreign_only" else ()
            )
        with pytest.raises(PermissionError):
            await pending.revalidate()
        with pytest.raises(PermissionError):
            pending.finalize()


@pytest.mark.parametrize("stage", ["authorization", "rollback", "exit"])
@pytest.mark.parametrize("drift", ["revision", "native", "graph"])
async def test_source_drift_at_terminal_awaits(
    migrated_database, tmp_path, monkeypatch, stage, drift
):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        original_clock = rt.production.core.clock

        def mutate():
            authority = rt.sources.privacy_authority
            if drift == "revision":
                authority.observations.record_authority(
                    "initial_closed", authority.state_snapshot()
                )
            elif drift == "native":
                authority.close_and_capture()
            else:
                rt.production.core.clock = copy(original_clock)

        if stage == "authorization":
            original = ProductionOwnerPasskeyAuthService.require_current_in_uow

            async def hook(self, *args):
                result = await original(self, *args)
                if self is rt.authority:
                    mutate()
                return result

            monkeypatch.setattr(ProductionOwnerPasskeyAuthService, "require_current_in_uow", hook)
        else:
            name = "rollback" if stage == "rollback" else "__aexit__"
            original = getattr(AsyncUnitOfWork, name)

            async def hook(self, *args):
                result = await original(self, *args)
                if self._transaction_lock is rt.factory._transaction_lock:
                    mutate()
                return result

            monkeypatch.setattr(AsyncUnitOfWork, name, hook)
        try:
            with pytest.raises((PermissionError, RuntimeError)):
                await pending.revalidate()
                pending.finalize()
        finally:
            rt.production.core.clock = original_clock


@pytest.mark.parametrize("misuse", ["duplicate", "early_finalize", "cancel"])
async def test_inflight_misuse_poisoning_is_permanent(
    migrated_database, tmp_path, monkeypatch, misuse
):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        entered, release = asyncio.Event(), asyncio.Event()
        original = ProductionOwnerPasskeyAuthService.require_current_in_uow

        async def gated(self, *args):
            result = await original(self, *args)
            if self is rt.authority:
                entered.set()
                await release.wait()
            return result

        monkeypatch.setattr(ProductionOwnerPasskeyAuthService, "require_current_in_uow", gated)
        task = asyncio.create_task(pending.revalidate())
        try:
            await asyncio.wait_for(entered.wait(), 3)
            if misuse == "cancel":
                task.cancel()
            elif misuse == "early_finalize":
                with pytest.raises(PermissionError):
                    pending.finalize()
            else:
                with pytest.raises(PermissionError):
                    await pending.revalidate()
            release.set()
            with pytest.raises(asyncio.CancelledError if misuse == "cancel" else PermissionError):
                await task
            with pytest.raises(PermissionError):
                pending.finalize()
        finally:
            release.set()
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)


@pytest.mark.parametrize("stage", ["lock", "rollback", "exit"])
@pytest.mark.parametrize("fault", ["expired", "backward", "invalid"])
async def test_clock_fault_after_await_prevents_publication(
    migrated_database, tmp_path, monkeypatch, stage, fault
):
    async with runtime(migrated_database, tmp_path) as rt:
        rt.clock.current += timedelta(seconds=2)
        pending = await rt.reader.privacy(rt.context)

        def mutate():
            if fault == "expired":
                rt.clock.current += timedelta(hours=1)
            elif fault == "backward":
                rt.clock.current -= timedelta(seconds=1)
            else:
                rt.clock.current = rt.clock.current.replace(tzinfo=timezone(timedelta(hours=1)))

        entered, release = asyncio.Event(), asyncio.Event()
        holder = None
        task = None
        try:
            if stage == "lock":

                async def hold():
                    async with rt.factory() as uow:
                        entered.set()
                        await release.wait()
                        await uow.rollback()

                holder = asyncio.create_task(hold())
                await asyncio.wait_for(entered.wait(), 3)
                original = AsyncUnitOfWork.__aenter__
                waiting = asyncio.Event()

                async def enter(self):
                    waiting.set()
                    return await original(self)

                monkeypatch.setattr(AsyncUnitOfWork, "__aenter__", enter)
                task = asyncio.create_task(pending.revalidate())
                await asyncio.wait_for(waiting.wait(), 3)
                mutate()
                release.set()
                await holder
            else:
                name = "rollback" if stage == "rollback" else "__aexit__"
                original = getattr(AsyncUnitOfWork, name)

                async def hook(self, *args):
                    result = await original(self, *args)
                    mutate()
                    return result

                monkeypatch.setattr(AsyncUnitOfWork, name, hook)
                task = asyncio.create_task(pending.revalidate())
            with pytest.raises((PermissionError, ValueError)):
                await task
            with pytest.raises(PermissionError):
                pending.finalize()
        finally:
            release.set()
            created = tuple(item for item in (holder, task) if item is not None)
            for item in created:
                if not item.done():
                    item.cancel()
            await asyncio.gather(*created, return_exceptions=True)


@pytest.mark.parametrize("method", ["rollback", "__aexit__"])
async def test_terminal_cleanup_failure_poisoned(migrated_database, tmp_path, monkeypatch, method):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        original = getattr(AsyncUnitOfWork, method)

        async def fail(self, *args):
            await original(self, *args)
            raise RuntimeError("synthetic cleanup failure")

        with monkeypatch.context() as patch:
            patch.setattr(AsyncUnitOfWork, method, fail)
            with pytest.raises(RuntimeError):
                await pending.revalidate()
            assert rt.factory._active_owner is None
            with pytest.raises(PermissionError):
                pending.finalize()


async def test_preexisting_clock_rollback_rejects_future_producer_time(migrated_database, tmp_path):
    async with runtime(migrated_database, tmp_path) as rt:
        rt.clock.current += timedelta(seconds=10)
        rt.sources.privacy_authority.close_and_capture()
        rt.clock.current -= timedelta(seconds=5)
        with pytest.raises(PermissionError):
            pending = await rt.reader.privacy(rt.context)
            await pending.revalidate()
            pending.finalize()


async def test_equal_factory_and_wrong_context_are_rejected(migrated_database, tmp_path):
    async with runtime(migrated_database, tmp_path) as rt:
        other = AsyncUnitOfWorkFactory(migrated_database.engine)
        try:
            with pytest.raises((TypeError, RuntimeError)):
                OwnerPrivacyReader(
                    household_id=rt.context.principal.household_id,
                    async_uow_factory=other,
                    clock=rt.clock,
                    authority=rt.authority,
                    sources=rt.sources,
                )
        finally:
            await other.aclose()
        with pytest.raises(TypeError):
            await rt.reader.privacy(object())
        with pytest.raises(TypeError):
            OwnerPrivacyReader(
                household_id=rt.context.principal.household_id,
                async_uow_factory=rt.factory,
                clock=rt.clock,
                authority=object(),
                sources=rt.sources,
            )


@pytest.mark.parametrize("drift", [False, True])
async def test_full_exit_precedes_finalize_and_queued_factory_user(
    migrated_database, tmp_path, monkeypatch, drift
):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        exiting, release, contender_waiting = asyncio.Event(), asyncio.Event(), asyncio.Event()
        order = []
        original = AsyncUnitOfWork.__aexit__
        gated = False

        async def exit_hook(self, *args):
            nonlocal gated
            selected = not gated and self._transaction_lock is rt.factory._transaction_lock
            if selected:
                gated = True
                exiting.set()
                await release.wait()
            result = await original(self, *args)
            if selected:
                order.append("exit_done")
            return result

        monkeypatch.setattr(AsyncUnitOfWork, "__aexit__", exit_hook)

        async def publish():
            await pending.revalidate()
            result = pending.finalize()
            assert rt.factory._active_owner is None
            order.append("finalized")
            return result

        async def contend():
            contender_waiting.set()
            async with rt.factory() as uow:
                order.append("contender_acquired")
                await uow.rollback()

        publisher = asyncio.create_task(publish())
        contender = None
        try:
            await asyncio.wait_for(exiting.wait(), 3)
            assert "finalized" not in order
            contender = asyncio.create_task(contend())
            await asyncio.wait_for(contender_waiting.wait(), 3)
            assert order == []
            if drift:
                rt.sources.privacy_authority.close_and_capture()
            release.set()
            if drift:
                with pytest.raises(RuntimeError):
                    await publisher
            else:
                assert (await publisher).local_authority_closed
            await contender
            assert order == (
                ["exit_done", "contender_acquired"]
                if drift
                else ["exit_done", "finalized", "contender_acquired"]
            )
        finally:
            release.set()
            tasks = [publisher] + ([] if contender is None else [contender])
            for task in tasks:
                if not task.done():
                    task.cancel()
            await asyncio.gather(*tasks, return_exceptions=True)


@pytest.mark.parametrize("change", ["second_owner", "native", "revision"])
async def test_actual_ordinary_auth_then_last_reader_check(
    migrated_database, tmp_path, monkeypatch, change
):
    from fastapi import HTTPException
    from tuntun_core.api import owner_reads

    async with runtime(migrated_database, tmp_path) as rt:

        async def ordinary(request, context):
            assert (
                await rt.authority.require_current_loopback_principal(context.principal)
                == context.principal
            )
            if change == "second_owner":
                extra_owner(migrated_database)
            elif change == "native":
                rt.sources.privacy_authority.close_and_capture()
            else:
                authority = rt.sources.privacy_authority
                authority.observations.record_authority(
                    "initial_closed", authority.state_snapshot()
                )

        monkeypatch.setattr(owner_reads, "revalidate_owner_request_context", ordinary)
        with pytest.raises(HTTPException) as caught:
            await owner_reads.require_exact_owner_privacy_read(
                object(), rt.reader.privacy, rt.context
            )
        assert caught.value.status_code == 503


@pytest.mark.parametrize("change", ["native", "clock", "poison"])
async def test_synchronous_projection_is_surrounded_by_final_checks(
    migrated_database, tmp_path, monkeypatch, change
):
    from tuntun_core.adapters.sqlcipher import owner_privacy_views

    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        await pending.revalidate()
        original = owner_privacy_views.project_owner_privacy

        def project(snapshot):
            result = original(snapshot)
            if change == "native":
                rt.sources.privacy_authority.close_and_capture()
            elif change == "clock":
                rt.clock.current += timedelta(hours=1)
            else:
                result.privacy_effects[0].__dict__["privacy_generation"] = True
            return result

        monkeypatch.setattr(owner_privacy_views, "project_owner_privacy", project)
        with pytest.raises((RuntimeError, PermissionError, ValueError)):
            pending.finalize()
        with pytest.raises(PermissionError):
            pending.finalize()


@pytest.mark.parametrize(
    "field,value",
    [
        ("owner_generation", True),
        ("household_id", UUID(int=900)),
        ("subject_id", "not-uuid"),
        ("authenticated_at", auth._NOW.replace(tzinfo=None)),
    ],
)
async def test_malformed_context_values_rejected(migrated_database, tmp_path, field, value):
    async with runtime(migrated_database, tmp_path) as rt:
        object.__setattr__(rt.context.principal, field, value)
        with pytest.raises((TypeError, ValueError, PermissionError)):
            await rt.reader.privacy(rt.context)


async def test_authority_factory_swap_after_preparation_rejected(migrated_database, tmp_path):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        replacement = AsyncUnitOfWorkFactory(migrated_database.engine)
        rt.authority._uow_factory = replacement
        try:
            with pytest.raises(TypeError):
                await pending.revalidate()
            with pytest.raises(PermissionError):
                pending.finalize()
        finally:
            rt.authority._uow_factory = rt.factory
            await replacement.aclose()


async def test_native_change_during_actual_worker_exit_is_not_published(
    migrated_database, tmp_path, monkeypatch
):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        entered = asyncio.Event()
        release = threading.Event()
        loop = asyncio.get_running_loop()
        original = UnitOfWork.__exit__

        def worker_exit(self, *args):
            if self.engine is migrated_database.engine:
                loop.call_soon_threadsafe(entered.set)
                if not release.wait(5):
                    raise AssertionError("worker exit gate not released")
            return original(self, *args)

        monkeypatch.setattr(UnitOfWork, "__exit__", worker_exit)

        async def publish():
            await pending.revalidate()
            return pending.finalize()

        task = asyncio.create_task(publish())
        try:
            await asyncio.wait_for(entered.wait(), 3)
            assert not task.done()
            rt.sources.privacy_authority.close_and_capture()
            release.set()
            with pytest.raises(RuntimeError):
                await task
            assert rt.factory._active_owner is None
            with pytest.raises(PermissionError):
                pending.finalize()
        finally:
            release.set()
            if not task.done():
                task.cancel()
            await asyncio.gather(task, return_exceptions=True)


async def test_duplicate_validation_after_authorization_poisons_publication(
    migrated_database, tmp_path
):
    async with runtime(migrated_database, tmp_path) as rt:
        pending = await rt.reader.privacy(rt.context)
        await pending.revalidate()
        with pytest.raises(PermissionError):
            await pending.revalidate()
        with pytest.raises(PermissionError):
            pending.finalize()
