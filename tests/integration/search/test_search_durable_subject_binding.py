from __future__ import annotations

from contextlib import asynccontextmanager
from datetime import timedelta
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest
from sqlalchemy.exc import IntegrityError
from tuntun_contracts.identity import IdentityDecision, IdentityStatus
from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
from tuntun_core.adapters.sqlcipher.search_subject_bindings import SqlSearchSubjectBindings
from tuntun_core.domain.profile import Profile, ProfileClass
from tuntun_core.services.budget.evidence import BudgetEvidenceService
from tuntun_core.services.context_builder import ContextBuilder
from tuntun_core.services.persona_builder import PersonaBuilder
from tuntun_core.services.personalized_turn_context import (
    PersonalizedTurnContextProvider,
    SessionLanguageRegistry,
    TranscribedTurn,
)

from tests.identity_support import StaticTask1IdentityKeyProvider
from tests.integration.identity.test_profile_consent_migration import _insert_household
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


class _Verified:
    def __init__(self, subject, clock):
        self.subject, self.clock = subject, clock

    async def require_current_for_turn(self, turn_id):
        return IdentityDecision(
            status=IdentityStatus.VERIFIED,
            subject_id=self.subject,
            reason_code="synthetic-trusted-identity-input",
            expires_at=self.clock.now() + timedelta(seconds=30),
        )


async def _profile(factory, clock):
    household, subject = uuid4(), uuid4()
    keys = StaticTask1IdentityKeyProvider().current_keys()
    crypto = ProfileCrypto(keys.profile.root_key, key_id=keys.profile.key_id)
    now = clock.now()
    adult = Profile(
        id=subject,
        household_id=household,
        guardian_id=None,
        guardian_generation=0,
        profile_class=ProfileClass.ADULT,
        encrypted_display_label=crypto.seal_display_label(household, subject, 1, "Synthetic adult"),
        encrypted_persona_traits=None,
        current_consent_receipt_ids=(),
        active=True,
        authority_generation=1,
        version=1,
        next_reenrollment_reminder_at=None,
        created_at=now,
        updated_at=now,
        revoked_at=None,
    )
    async with factory() as original:
        await original.run_sync(lambda tx: _insert_household(tx, household, now))
        await original.profiles.insert(adult)
        await original.commit()
    return adult


@asynccontextmanager
async def _case(tmp_path, clock, *, verified=True):
    async with _production_case(tmp_path, clock) as (production, factory):
        adult = await _profile(factory, clock) if verified else None
        identity = _Verified(adult.id, clock) if adult is not None else _Guest(clock)
        profiles = (
            production.task1_identity.identity_services.profiles if verified else _NoProfiles()
        )
        network = _NoNetwork()
        runtime = production.compose_controlled_search(
            identity=identity,
            profiles=profiles,
            citation_head_transport=network,
            source_resolver=network,
            commitment_root=b"s" * 32,
            commitment_key_id="durable-search-test-v1",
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
            clock,
            search_subjects=runtime.workflow._authority_provider,
        )
        sessions.register_session_ended_handler(provider.on_session_ended)
        admission = await sessions.open(
            adult.household_id if adult is not None else uuid4(),
            uuid4(),
            context_session_id=uuid4(),
        )
        context = await provider.prepare(admission.turn_id, TranscribedTurn("hello", "en"))
        workflow = runtime.workflow
        record = workflow._handoff.begin(admission.turn_id, provider_context=context)
        permit = workflow._handoff.status_start(record)
        yield SimpleNamespace(
            production=production,
            factory=factory,
            adult=adult,
            workflow=workflow,
            record=record,
            permit=permit,
            admission=admission,
            clock=clock,
            repository=production._search_status_repository,
        )


async def _start(c):
    await c.workflow._start_status(c.record, ownership=c.permit)
    assert c.record.status.acknowledgment == "committed"
    assert c.record.status.cursor is not None


async def _binding_row(c):
    async with c.factory() as original:
        row = await original.run_sync(
            lambda tx: tuple(
                tx.exec_driver_sql(
                    "SELECT * FROM search_operation_subject_bindings WHERE operation_id=?",
                    (c.record.status.cursor.key.operation_id.bytes,),
                ).one()
            )
        )
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    return row


async def _select(c):
    def select_and_assert(tx):
        # SearchStatusEvidence is not an allowed native worker result.
        evidence = c.repository.select_in_uow(tx, household_id=c.admission.household_id)
        assert evidence is not None
        assert evidence.operation_key == c.record.status.cursor.key
        assert evidence.phase == "starting"
        # Implicit None: no custom object or side-channel leaves this worker.

    async with c.factory() as original:
        await original.run_sync(select_and_assert)
        await original.rollback()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "rolled_back"
    assert original.transaction_outcome.exit_complete


@pytest.mark.parametrize("verified", [True, False])
async def test_actual_start_commits_authenticated_subject_current_and_watermark(
    tmp_path, route_clock, verified
):
    async with _case(tmp_path, route_clock, verified=verified) as c:
        await _start(c)
        row = await _binding_row(c)
        key = c.record.status.cursor.key
        assert row[:4] == (
            key.operation_id.bytes,
            key.household_id.bytes,
            key.admission_sequence,
            c.admission.turn_id.bytes,
        )
        assert row[4:8] == (
            ("verified", str(c.adult.id), 1, "adult")
            if verified
            else ("guest", None, None, "guest")
        )
        assert row[8] == c.permit._process_epoch.bytes
        assert len(row[11]) == 32
        await _select(c)  # Exact key/phase assertions run inside the original worker.
        async with c.factory() as original:
            pointer = await original.run_sync(
                lambda tx: tuple(
                    tx.exec_driver_sql(
                        "SELECT last_sequence,current_operation_id,current_sequence "
                        "FROM search_status_household WHERE household_id=?",
                        (key.household_id.bytes,),
                    ).one()
                )
            )
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"
        assert pointer == (key.admission_sequence, key.operation_id.bytes, key.admission_sequence)


@pytest.mark.parametrize(
    ("table", "event"),
    [
        ("search_operation_subject_bindings", "INSERT"),
        ("search_status_current", "INSERT"),
        ("search_status_household", "UPDATE"),
    ],
    ids=["sidecar", "current", "watermark"],
)
async def test_start_write_failure_rolls_back_subject_current_and_sequence(
    tmp_path, route_clock, table, event
):
    async with _case(tmp_path, route_clock) as c:

        def install_failure(tx):
            tx.exec_driver_sql(
                f"CREATE TRIGGER synthetic_start_failure BEFORE {event} ON {table} "
                "BEGIN SELECT RAISE(ABORT,'synthetic admission write failure'); END"
            )

        async with c.factory() as original:
            await original.run_sync(install_failure)
            await original.commit()
        before = await _snapshot(c.factory)
        with pytest.raises(IntegrityError, match="synthetic admission write failure"):
            await c.workflow._start_status(c.record, ownership=c.permit)
        assert c.record.status.acknowledgment == "rolled_back"
        assert c.record.status.cursor is None
        assert await _snapshot(c.factory) == before


@pytest.mark.parametrize("damage", ["missing", "mac", "epoch", "turn", "key_id"])
async def test_admitted_projection_rejects_missing_or_tampered_binding(
    tmp_path, route_clock, damage
):
    async with _case(tmp_path, route_clock) as c:
        await _start(c)
        operation = c.record.status.cursor.key.operation_id.bytes

        def damage_private_database(tx):
            # Adversarial scratch-data corruption, not a repository erase path.
            if damage == "missing":
                tx.exec_driver_sql("DROP TRIGGER search_operation_subject_owned_no_delete")
                tx.exec_driver_sql(
                    "DELETE FROM search_operation_subject_bindings WHERE operation_id=?",
                    (operation,),
                )
            else:
                tx.exec_driver_sql("DROP TRIGGER search_operation_subject_no_update")
                column, value = {
                    "mac": ("integrity_hmac", b"x" * 32),
                    "epoch": ("process_epoch", uuid4().bytes),
                    "turn": ("turn_id", uuid4().bytes),
                    "key_id": ("integrity_key_id", "unknown-test-key"),
                }[damage]
                tx.exec_driver_sql(
                    f"UPDATE search_operation_subject_bindings SET {column}=? WHERE operation_id=?",
                    (value, operation),
                )

        async with c.factory() as original:
            await original.run_sync(damage_private_database)
            await original.commit()
        before = await _snapshot(c.factory)
        with pytest.raises(PermissionError, match="search_operation_subject_unavailable"):
            await _select(c)
        assert await _snapshot(c.factory) == before


async def test_committed_readback_authenticates_history_without_renewing_identity(
    tmp_path, route_clock
):
    async with _case(tmp_path, route_clock) as c:
        await _start(c)
        binding = await _binding_row(c)
        c.clock.advance(31)

        def revoke_subject(tx):
            tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=authority_generation+1,"
                "active=0 WHERE id=?",
                (str(c.adult.id),),
            )

        async with c.factory() as original:
            await original.run_sync(revoke_subject)
            await original.commit()
        await _select(c)  # Historical key/phase authenticated without renewing identity.
        assert await _binding_row(c) == binding
        async with c.factory() as original:
            await original.run_sync(
                lambda tx: c.repository.verify_started_in_uow(
                    tx,
                    key=c.record.status.cursor.key,
                    household_id=c.admission.household_id,
                    operation_id=c.record.status.cursor.key.operation_id,
                    turn_id=c.admission.turn_id,
                    context_session_id=c.admission.context_session_id,
                    admitted_at=c.permit._admitted_at,
                )
            )
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"


async def test_unknown_retained_mac_root_does_not_authenticate_existing_binding(
    tmp_path, route_clock
):
    async with _case(tmp_path, route_clock) as c:
        await _start(c)
        wrong = SqlSearchSubjectBindings(
            BudgetEvidenceService(
                b"z" * 32,
                c.repository._budget_evidence._key_id,
                route_clock,
            )
        )

        def require_wrong_root(tx):
            # The negative oracle must be the codec refusal, not rejection of a
            # SearchOperationSubjectBinding returned across the worker boundary.
            wrong.require(
                tx,
                key=c.record.status.cursor.key,
                turn_id=c.admission.turn_id,
                admitted_at=c.permit._admitted_at,
            )

        before = await _snapshot(c.factory)
        async with c.factory() as original:
            with pytest.raises(PermissionError, match="^search_operation_subject_unavailable$"):
                await original.run_sync(require_wrong_root)
            await original.rollback()
        assert original.terminal_release_complete
        assert original.transaction_outcome.state == "rolled_back"
        assert original.transaction_outcome.exit_complete
        assert await _snapshot(c.factory) == before
