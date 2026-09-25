"""Private production read, real SQLCipher; no session/identity/start claim."""

from contextlib import asynccontextmanager
from datetime import timedelta
from uuid import uuid4

import pytest
from tuntun_contracts.identity import PersonaProjection
from tuntun_core.bootstrap.container import _ProductionSearchTurnAuthorityProvider
from tuntun_core.bootstrap.installed_live_cloud_production import _GuestOnlyIdentity
from tuntun_core.domain.profile import ProfileClass
from tuntun_core.services.personalized_turn_context import ActiveSessionContext
from tuntun_core.services.sessions.manager import SessionManager
from tuntun_core.services.sessions.turn_coordinator import TurnCoordinator
from tuntun_core.services.storage_time import utc_storage

from tests.fixtures.search_answer_path import answer_fixture
from tests.integration.search.test_search_status_budget_writes import (
    _snapshot,
    database,
    route_clock,
)

pytest_plugins = ("tests.fixtures.budget",)
pytestmark = pytest.mark.asyncio
__all__ = ["database", "route_clock"]


class _NoSearch:
    def __init__(self, fixture):
        self.fixture = fixture

    def build_for(self, **kwargs):
        raise AssertionError("subject read must not build a search operation")


class _UnusedIdentity:
    async def require_current_for_turn(self, turn_id):
        raise AssertionError("private subject read is not an identity admission")


class _CapturedProjection:
    """Isolation seam for corrupt SQL tests, never authentic identity proof."""

    def __init__(self, projection):
        assert type(projection) is PersonaProjection
        self.projection = projection

    async def get_persona_projection(self, household_id, subject_id, observed_at):
        return self.projection


@asynccontextmanager
async def _fixture(database, route_clock, catalog, budget_evidence):
    async def forbidden(payload):
        raise AssertionError("subject read cannot dispatch a provider request")

    async with answer_fixture(
        database,
        route_clock,
        catalog,
        budget_evidence,
        invoke=forbidden,
        orchestrators=_NoSearch,
        subject_mode="unprepared",
    ) as fixture:
        assert fixture.capture is None and fixture.provider_context is None
        assert fixture.bridge._subject_source is None
        assert fixture.bridge._subject_preparation is None
        yield fixture
        assert fixture.workflow._handoff.current is None


def _authority(fixture, *, profiles=None):
    sessions = SessionManager(
        TurnCoordinator(
            fixture.guard,
            object(),
            fixture.clock,
            privacy_authority=fixture.privacy,
            operations=fixture.tracker,
        )
    )
    return _ProductionSearchTurnAuthorityProvider(
        sessions=sessions,
        identity=_UnusedIdentity(),
        profiles=fixture.identity_services.profiles if profiles is None else profiles,
        uow_factory=fixture.database.factory,
        privacy_authority=fixture.privacy,
        consent_evidence=fixture.identity_services.consent_evidence,
        clock=fixture.clock,
    )


def _context(fixture):
    return ActiveSessionContext(
        id=fixture.admission.context_session_id,
        household_id=fixture.adult.household_id,
    )


async def _captured_projection(fixture):
    projection = await fixture.identity_services.profiles.get_persona_projection(
        fixture.adult.household_id,
        fixture.adult.id,
        fixture.clock.now(),
    )
    assert type(projection) is PersonaProjection and projection.role == "adult"
    return _CapturedProjection(projection)


async def _seed_job(fixture, *, subject_id, state, expired, operation="profile.delete"):
    now = fixture.clock.now()
    first = utc_storage(now - timedelta(days=2))
    expiry = utc_storage(now + timedelta(days=-1 if expired else 1))

    def insert(tx):
        tx.exec_driver_sql(
            "INSERT INTO idempotency_receipts "
            "(id,operation,scope,idempotency_key,state,result_hmac_key_id,"
            "result_hmac_b64,first_seen_at,last_seen_at,expires_at) "
            "VALUES(?,?,?,?,?,NULL,NULL,?,?,?)",
            (
                str(uuid4()),
                operation,
                f"profile:{subject_id}",
                str(uuid4()),
                state,
                first,
                first,
                expiry,
            ),
        )

    # Deliberate schema-shape negative seed: no accepted deletion claim.
    async with fixture.database.factory() as original:
        await original.run_sync(insert)
        await original.commit()


@pytest.mark.parametrize("state", ("open", "backup_reconciliation_pending", "complete", ""))
@pytest.mark.parametrize("expired", (False, True))
async def test_exact_target_deletion_row_denies_regardless_state_or_ttl(
    database, route_clock, catalog, budget_evidence, state, expired
):
    async with _fixture(database, route_clock, catalog, budget_evidence) as fixture:
        await _seed_job(fixture, subject_id=fixture.adult.id, state=state, expired=expired)
        before = await _snapshot(database)
        with pytest.raises(PermissionError, match="^search_subject_deletion_pending$"):
            await _authority(fixture)._subject_authority(
                _context(fixture), fixture.adult.id, fixture.clock.now()
            )
        assert await _snapshot(database) == before


@pytest.mark.parametrize("case", ("no_job", "other_subject", "other_operation"))
async def test_exact_scope_deny_does_not_block_unrelated_subject_or_operation(
    database, route_clock, catalog, budget_evidence, case
):
    async with _fixture(database, route_clock, catalog, budget_evidence) as fixture:
        if case != "no_job":
            await _seed_job(
                fixture,
                subject_id=uuid4() if case == "other_subject" else fixture.adult.id,
                state="open",
                expired=False,
                operation="profile.export" if case == "other_operation" else "profile.delete",
            )
        before = await _snapshot(database)
        assert await _authority(fixture)._subject_authority(
            _context(fixture), fixture.adult.id, fixture.clock.now()
        ) == (ProfileClass.ADULT, 1)
        assert await _snapshot(database) == before


@pytest.mark.parametrize(
    ("raw", "storage_type"),
    (("٢", "text"), (b"2", "blob"), (1.5, "real")),
    ids=("unicode_digit_text", "blob", "fractional_real"),
)
async def test_noninteger_stored_generation_is_not_coerced(
    database, route_clock, catalog, budget_evidence, raw, storage_type
):
    async with _fixture(database, route_clock, catalog, budget_evidence) as fixture:
        # Capture a real safe projection before corrupting the synthetic row;
        # bypass only the persona loader to isolate this adapter's raw SQL read.
        # The database, worker, transaction and production method remain real.
        profiles = await _captured_projection(fixture)

        def corrupt(tx):
            tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=? WHERE id=?",
                (raw, str(fixture.adult.id)),
            )
            row = tx.exec_driver_sql(
                "SELECT typeof(authority_generation),authority_generation FROM subjects WHERE id=?",
                (str(fixture.adult.id),),
            ).fetchone()
            assert row is not None and row[0] == storage_type and row[1] == raw

        async with database.factory() as original:
            await original.run_sync(corrupt)
            await original.commit()
        before = await _snapshot(database)
        with pytest.raises(PermissionError, match="^search_subject_authority_unavailable$"):
            await _authority(fixture, profiles=profiles)._subject_authority(
                _context(fixture), fixture.adult.id, fixture.clock.now()
            )
        assert await _snapshot(database) == before


async def test_ascii_numeric_input_canonicalized_by_affinity_remains_valid(
    database, route_clock, catalog, budget_evidence
):
    async with _fixture(database, route_clock, catalog, budget_evidence) as fixture:
        profiles = await _captured_projection(fixture)

        def canonicalize(tx):
            tx.exec_driver_sql(
                "UPDATE subjects SET authority_generation=? WHERE id=?",
                ("2", str(fixture.adult.id)),
            )
            row = tx.exec_driver_sql(
                "SELECT typeof(authority_generation),authority_generation FROM subjects WHERE id=?",
                (str(fixture.adult.id),),
            ).fetchone()
            assert row is not None and row[0] == "integer" and type(row[1]) is int
            assert row[1] == 2

        async with database.factory() as original:
            await original.run_sync(canonicalize)
            await original.commit()
        before = await _snapshot(database)
        assert await _authority(fixture, profiles=profiles)._subject_authority(
            _context(fixture), fixture.adult.id, fixture.clock.now()
        ) == (ProfileClass.ADULT, 2)
        assert await _snapshot(database) == before


@pytest.mark.parametrize("case", ("wrong_household", "inactive", "projection_class_drift"))
async def test_subject_scope_activity_and_projection_class_remain_required(
    database, route_clock, catalog, budget_evidence, case
):
    async with _fixture(database, route_clock, catalog, budget_evidence) as fixture:
        profiles = await _captured_projection(fixture)
        context = _context(fixture)
        message = "search_subject_authority_unavailable"
        if case == "wrong_household":
            context = ActiveSessionContext(id=context.id, household_id=uuid4())
        elif case == "inactive":
            async with database.factory() as original:
                await original.run_sync(
                    lambda tx: _set_inactive(tx, fixture.adult.id, fixture.clock.now())
                )
                await original.commit()
        else:
            projection = profiles.projection.model_copy(update={"role": "owner"})
            profiles = _CapturedProjection(projection)
            message = "search_profile_projection_stale"
        before = await _snapshot(database)
        with pytest.raises(PermissionError, match=f"^{message}$"):
            await _authority(fixture, profiles=profiles)._subject_authority(
                context, fixture.adult.id, fixture.clock.now()
            )
        assert await _snapshot(database) == before


def _set_inactive(tx, subject_id, now):
    tx.exec_driver_sql(
        "UPDATE subjects SET active=0,revoked_at=? WHERE id=?",
        (utc_storage(now), str(subject_id)),
    )


async def test_installed_guest_only_identity_remains_explicit_none():
    assert await _GuestOnlyIdentity().require_current_for_turn(uuid4()) is None
