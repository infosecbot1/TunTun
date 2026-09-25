"""Existing-interface projection must reject missing durable subject linkage."""

from __future__ import annotations

from pathlib import Path
from uuid import uuid4

import pytest
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)

from tests.integration.search.test_search_process_binding_baseline import (
    _Guest,
    _NoNetwork,
    _NoProfiles,
    _production_case,
    _snapshot,
    route_clock,
)

__all__ = ["route_clock"]
pytestmark = pytest.mark.asyncio


async def test_genuine_preroute_current_without_subject_linkage_is_not_projectable(
    tmp_path, route_clock
):
    async with _production_case(tmp_path, route_clock) as (production, factory):
        identity, profiles, network = _Guest(route_clock), _NoProfiles(), _NoNetwork()
        runtime = production.compose_controlled_search(
            identity=identity,
            profiles=profiles,
            citation_head_transport=network,
            source_resolver=network,
            commitment_root=b"s" * 32,
            commitment_key_id="durable-linkage-baseline-v1",
        )
        sessions = production.session_manager
        privacy = production.privacy_post_response.authority
        privacy.reopen_after_verified_owner(privacy.observe_closed_for_verified_owner())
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
        handoff = runtime.workflow._handoff
        record = handoff.begin(admission.turn_id, provider_context=context)
        permit = handoff.status_start(record)
        assert permit._subject.kind == "guest" and permit._subject.subject_id is None
        production.core_process_lease.require_held()
        await runtime.workflow._start_status(record, ownership=permit)
        assert record.status.acknowledgment == "committed"
        key = record.status.cursor.key

        def remove_only_scratch_link_if_present(tx):
            table = tx.exec_driver_sql(
                "SELECT 1 FROM sqlite_master WHERE type='table' "
                "AND name='search_operation_subject_bindings'"
            ).first()
            if table is not None:
                # Deliberate scratch corruption, never a production erase API.
                tx.exec_driver_sql("DROP TRIGGER search_operation_subject_owned_no_delete")
                assert (
                    tx.exec_driver_sql(
                        "DELETE FROM search_operation_subject_bindings WHERE operation_id=?",
                        (key.operation_id.bytes,),
                    ).rowcount
                    == 1
                )
            assert (
                tx.exec_driver_sql(
                    "SELECT operation_id FROM search_status_current WHERE household_id=?",
                    (admission.household_id.bytes,),
                ).scalar_one()
                == key.operation_id.bytes
            )

        async with factory() as original:
            await original.run_sync(remove_only_scratch_link_if_present)
            await original.commit()
        assert original.terminal_release_complete
        before = await _snapshot(factory)

        def select_for_denial(tx):
            # Keep custom evidence inside its original transaction worker.
            production._search_status_repository.select_in_uow(
                tx, household_id=admission.household_id
            )

        async with factory() as reader:
            with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
                await reader.run_sync(select_for_denial)
            await reader.rollback()
        assert reader.terminal_release_complete
        assert reader.transaction_outcome.state == "rolled_back"
        assert await _snapshot(factory) == before
        production.core_process_lease.require_held()
