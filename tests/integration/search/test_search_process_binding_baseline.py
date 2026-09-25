"""Existing-interface start admission must retain its actual process lease."""

from __future__ import annotations

import asyncio
import sys
from contextlib import asynccontextmanager, suppress
from datetime import timedelta
from pathlib import Path
from uuid import uuid4

import pytest
from alembic import command
from alembic.config import Config
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWorkFactory
from tuntun_core.adapters.sqlcipher.engine import create_sqlcipher_engine
from tuntun_core.bootstrap import container as container_module
from tuntun_core.bootstrap.container import ProductionContainer
from tuntun_core.config.paths import ApplicationPaths
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)
from tuntun_testing.openai_runtime_identity import (
    installed_test_production_openai_runtime_identity,
)

from tests.identity_support import StaticTask1IdentityKeyProvider
from tests.integration.identity.test_production_container_wiring import (
    _budget_evidence,
    _price_catalog,
    _privacy_component_ports,
    _PrivacyAuditAppender,
    _provider_defaults_path,
    _ReachyTurnSafety,
    _UnusedTimerPromptPlayer,
)
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot_in_uow,
    route_clock,
)

__all__ = ["route_clock"]
pytestmark = pytest.mark.asyncio
_CUSTODY = []


class _Guest:
    def __init__(self, clock):
        self.clock = clock

    async def require_current_for_turn(self, turn_id):
        return IdentityDecision(
            status=IdentityStatus.UNKNOWN,
            subject_id=None,
            reason_code="deliberate-synthetic-guest",
            expires_at=self.clock.now() + timedelta(seconds=30),
        )


class _NoProfiles:
    async def get_persona_projection(self, *args):
        raise AssertionError("deliberate guest must not read a profile")


class _NoNetwork:
    async def resolve(self, *args):
        raise AssertionError("start regression must not resolve a hostname")

    async def head(self, *args, **kwargs):
        raise AssertionError("start regression must not make a network request")


@asynccontextmanager
async def _production_case(tmp_path, clock, *, wrong_database=False, privacy=True):
    paths = ApplicationPaths.create(tmp_path / "search-process-binding")
    database = paths.data / ("other.db" if wrong_database else "tuntun.db")
    key = bytes([1]) * 32
    config = Config("apps/core/alembic.ini")
    config.attributes["sqlcipher_path"] = database
    config.attributes["sqlcipher_key"] = key
    command.upgrade(config, "head")
    engine = create_sqlcipher_engine(database, key)
    custody = {"engine": engine, "factory": None, "production": None}
    _CUSTODY.append(custody)
    try:
        factory = AsyncUnitOfWorkFactory(engine)
        custody["factory"] = factory
        with installed_test_production_openai_runtime_identity(container_module, paths):
            production = ProductionContainer.build(
                reachy=_ReachyTurnSafety(),
                sqlcipher_uow_factory=factory,
                timer_prompt_player=_UnusedTimerPromptPlayer(),
                task1_identity_key_provider=StaticTask1IdentityKeyProvider(),
                clock=clock,
                price_catalog=_price_catalog(),
                budget_evidence=_budget_evidence(clock),
                provider_defaults_path=_provider_defaults_path(tmp_path),
                privacy_post_response_enabled=privacy,
                privacy_component_ports=_privacy_component_ports() if privacy else None,
                privacy_audit_appender=_PrivacyAuditAppender() if privacy else None,
            )
        custody["production"] = production
        # No lifecycle/worker/provider is started. This genuine scanner sees the
        # empty scratch database under its original writer before turn admission.
        if privacy:
            async with factory() as original:
                await original.run_sync(
                    production._search_status_repository.install_legacy_index_in_uow
                )
                await original.commit()
        yield production, factory
    finally:
        primary = sys.exception()
        try:
            production = custody["production"]
            if production is not None:
                active = production.session_manager.active
                if active is not None:
                    record = production.controlled_search.workflow._handoff.current
                    if record is not None and record.lease is not None:
                        assert (
                            record.status.attempt is None or record.status.attempt.original is None
                        )
                        # Lifetime-only completion for this never-dispatched body;
                        # not durable cleanup, handoff retirement or readiness.
                        record.lease.finish_body()
                        record.lease = None
                    async with asyncio.timeout(10):
                        await production.session_manager.finish(active.turn_id)
            if custody["factory"] is not None:
                await custody["factory"].aclose()
            engine.dispose()
            if production is not None:
                production.core_process_lease.release_after_shutdown()
        except BaseException as cleanup:
            # Preserve original/native owners on uncertainty; never erase the
            # private database beneath an unresolved fixture owner.
            if primary is None:
                raise
            with suppress(BaseException):
                BaseException.add_note(
                    primary, f"process baseline cleanup: {type(cleanup).__name__}"
                )
        else:
            _CUSTODY.remove(custody)


async def _snapshot(factory):
    async with factory() as original:
        return await original.run_sync(_snapshot_in_uow)


@pytest.mark.parametrize(
    ("released", "wrong_database"),
    [(False, False), (True, False), (False, True)],
    ids=["held-control", "released-denied", "wrong-database-denied"],
)
async def test_actual_search_start_requires_its_original_process_lease(
    tmp_path, route_clock, released, wrong_database
):
    async with _production_case(tmp_path, route_clock, wrong_database=wrong_database) as (
        production,
        factory,
    ):
        identity, profiles = _Guest(route_clock), _NoProfiles()
        network = _NoNetwork()
        runtime = production.compose_controlled_search(
            identity=identity,
            profiles=profiles,
            citation_head_transport=network,
            source_resolver=network,
            commitment_root=b"s" * 32,
            commitment_key_id="search-process-baseline-v1",
        )
        sessions = production.session_manager
        authority = production.privacy_post_response.authority
        authority.reopen_after_verified_owner(authority.observe_closed_for_verified_owner())
        provider = PersonalizedTurnContextProvider(
            sessions,
            identity,
            profiles,
            SessionLanguageRegistry(),
            ContextBuilder(PersonaBuilder.from_directory(Path("prompts"))),
            route_clock,
            search_subjects=runtime.workflow._authority_provider,
        )
        sessions.register_session_ended_handler(provider.on_session_ended)
        admission = await sessions.open(uuid4(), uuid4(), context_session_id=uuid4())
        context = await provider.prepare(admission.turn_id, TranscribedTurn("hello", "en"))
        workflow = runtime.workflow
        record = workflow._handoff.begin(admission.turn_id, provider_context=context)
        permit = workflow._handoff.status_start(record)
        assert permit._subject.kind == "guest" and permit._subject.subject_id is None
        production.core_process_lease.require_held()
        if released:
            production.core_process_lease.release_after_shutdown()
            with pytest.raises(RuntimeError, match="^core_process_lease_not_held$"):
                production.core_process_lease.require_held()
        before = await _snapshot(factory)
        if released or wrong_database:
            with pytest.raises((PermissionError, RuntimeError)):
                await workflow._start_status(record, ownership=permit)
            assert record.status.acknowledgment == "rolled_back"
            assert record.status.cursor is None
            assert await _snapshot(factory) == before
        else:
            await workflow._start_status(record, ownership=permit)
            assert record.status.acknowledgment == "committed"
            assert record.status.cursor.phase == "starting"
            assert await _snapshot(factory) != before
