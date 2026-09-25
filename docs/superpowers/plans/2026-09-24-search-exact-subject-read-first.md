# Search Exact Subject Read First Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Make the existing production search subject read reject malformed stored authority and an exact target's profile-deletion job without changing its guest or non-search paths.

**Architecture:** Replace only `_ProductionSearchTurnAuthorityProvider._subject_authority` in bootstrap with a strict SQL observation and exact deletion-scope deny predicate. The existing private method is the real production caller; no unused helper, public authority API, migration, or new registry is introduced. This is an intermediate read-hardening milestone, not exact-context binding or atomic status admission.

**Tech Stack:** Python `==3.12.*` as required by root/core pyproject files, pytest/pytest-asyncio, SQLAlchemy, actual SQLCipher, existing `.venv` and synthetic fixtures; no dependency change.

## Global Constraints

- SOURCE-ONLY plan; ROOT alone owns runtime authorization and execution.
- Required cwd: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- Preserve the large dirty tree and all unrelated source/test changes.
- No Git operations, dependency sync/install/download, installed state, network/provider dispatch, listeners, native apps, credentials, robot, or VPN operations.
- Use only private temporary synthetic SQLCipher data in the proposed tests. SQL fixture writes establish negative storage conditions, not accepted deletion or verified identity authority.
- No migrations, persisted identity linkage, quiesce, deletion completion, process-lease changes, or claim that search status admission has become safe.
- Exact-context capture and same-writer admission checks remain mandatory subsequent work. This task neither replaces nor partially activates their protocol.
- Ordinary non-search personalization and explicit installed `_GuestOnlyIdentity` behavior remain unchanged.
- No production or test code was edited while authoring this plan. Runtime results below are expectations, not observed passes.

---

## Source basis and finite scope

`apps/core/src/tuntun_core/bootstrap/container.py:2213–2262` currently gets a
persona, then reads `subjects` using `ProfileClass(str(row[0]))`,
`int(str(row[1]))`, and `int(str(row[3]))`. It has no deletion-job predicate.
`prepare` at 2140–2211 uses this method for verified subjects; guest branches
do not call it. We retain this ordering and return signature.

`apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py:3103–3153`
stores `operation='profile.delete'` and `scope='profile:<canonical UUID>'` in
`idempotency_receipts`. That table's source schema is
`adapters/sqlcipher/foundation_0001.py:163–189`; state is not restricted to an
enum, and timestamps need not imply an active TTL. Any exact operation/scope
match denies here, including completed, expired, or malformed-state rows. It
does not grant deletion authority. An unrelated scope or different operation
does not deny this subject.

Migration `0002_profiles_consent_enrollment.py:14–63` gives
`authority_generation` INTEGER affinity but only `>=1`, not a storage-class
check. SQLite can retain nonnumeric TEXT/BLOB there. The test asserts the real
stored type before asking the adapter to reject it. Binding ASCII text `"2"`
normally stores INTEGER 2; it is intentionally accepted as canonical stored
authority. These are stored-type claims, not claims about original SQL input
types. Python `int("٢")` accepts the Arabic-Indic digit; SQLite does not treat it
as an ASCII numeric literal. Its TEXT storage supplies the coercion regression.

`tests/fixtures/search_answer_path.py:196–406` already composes real identity
repository facades, encrypted synthetic profile, genuine fixture consent setup,
and local-only provider leaves. Existing
`tests/integration/search/test_search_status_answer_path.py:144–188` exercises
this exact private production method through a native read without claiming
session admission/current identity. Reuse that boundary and fixture.

`tests/integration/search/test_search_status_budget_writes.py:75–107` supplies
the actual SQLCipher fixture: private `owned-budget` directory mode 0700,
fixture-only key, current source migrations, factory close, engine dispose, and
deletion of only its exact DB/WAL/SHM paths. `_snapshot` at 198–214 returns
plain immutable table snapshots through the actual UoW. Normal cleanup is that
fixture's cleanup; ROOT must reconcile leftovers after timeout/uncertain exit
before another runtime gate. No broad recursive cleanup is prescribed.

## File map

- Modify: `apps/core/src/tuntun_core/bootstrap/container.py`, replacing only the existing `_subject_authority` body below. All its imports already exist.
- Create: `tests/integration/search/test_production_search_subject_read.py`, complete code below.
- Existing fixtures/tests remain unmodified. No package or schema file changes.

### Task 1: Strict production subject read with exact deletion denial

**Interfaces:**

- Consumes the existing `ActiveSessionContext`, `UUID`, `datetime`, `ProfileProjectionPort`, and actual `AsyncUnitOfWorkFactory`.
- Preserves `async _subject_authority(self, session: ActiveSessionContext, subject_id: UUID, now: datetime) -> tuple[ProfileClass, int]`.
- Produces only `(profile_class, generation)` after a strict current read. It is not an admission capability, context capture, or restart proof.
- Errors remain content-free: `search_subject_authority_unavailable`, existing `search_profile_projection_stale`, or new `search_subject_deletion_pending`.

- [ ] **Step 1: Add the complete regression module.**

```python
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
    ) as fixture:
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
                str(uuid4()), operation, f"profile:{subject_id}", str(uuid4()),
                state, first, first, expiry,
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
        await _seed_job(
            fixture, subject_id=fixture.adult.id, state=state, expired=expired
        )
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
```

- [ ] **Step 2: ROOT audits the test source and then authorizes the exact behavioral RED command.**

Use the complete `bounded` wrapper in Task 2, then:

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_production_search_subject_read.py::test_exact_target_deletion_row_denies_regardless_state_or_ttl \
  'tests/integration/search/test_production_search_subject_read.py::test_noninteger_stored_generation_is_not_coerced[unicode_digit_text]'
```

Expected behavioral RED: the existing adapter accepts the active profile despite
its own deletion row, and accepts TEXT Arabic-Indic generation via `int(str())`.
Fixture/setup/collection errors are not behavioral RED and must be resolved
within scope before any production edit. Do not weaken constraints or disable
FKs/checks to force the malformed-storage case to seed.

- [ ] **Step 3: Replace the existing method with this complete implementation.**

```python
    async def _subject_authority(
        self,
        session: ActiveSessionContext,
        subject_id: UUID,
        now: datetime,
    ) -> tuple[ProfileClass, int]:
        if (
            type(session) is not ActiveSessionContext
            or type(session.household_id) is not UUID
            or session.household_id.int == 0
            or type(subject_id) is not UUID
            or subject_id.int == 0
        ):
            raise PermissionError("search_subject_authority_unavailable")
        projection = await self._profiles.get_persona_projection(
            session.household_id,
            subject_id,
            now,
        )
        if type(projection) is not PersonaProjection:
            raise TypeError("profile projection must be exact")
        try:
            projected_profile = ProfileClass(projection.role)
        except ValueError:
            raise PermissionError("search_profile_projection_stale") from None

        def require_subject(transaction: UnitOfWorkProtocol) -> tuple[str, int]:
            row = transaction.exec_driver_sql(
                "SELECT s.profile_class,s.active,s.revoked_at,s.authority_generation,"
                "EXISTS(SELECT 1 FROM idempotency_receipts AS jobs "
                "WHERE jobs.operation='profile.delete' AND jobs.scope=?) "
                "FROM subjects AS s WHERE s.id=? AND s.household_id=?",
                (f"profile:{subject_id}", str(subject_id), str(session.household_id)),
            ).fetchone()
            if row is None:
                raise PermissionError("search_subject_authority_unavailable")
            profile_value, active, revoked_at, generation, deletion_exists = row
            if (
                type(profile_value) is not str
                or profile_value not in {"owner", "adult", "k2", "n1"}
                or type(active) is not int
                or active != 1
                or revoked_at is not None
                or type(generation) is not int
                or not 1 <= generation <= 9_223_372_036_854_775_807
                or type(deletion_exists) is not int
                or deletion_exists not in (0, 1)
            ):
                raise PermissionError("search_subject_authority_unavailable")
            if deletion_exists == 1:
                raise PermissionError("search_subject_deletion_pending")
            # Keep the native worker result primitive; construct enum on-loop.
            return profile_value, generation

        async with self._uow_factory() as uow:
            profile_value, authority_generation = await uow.run_sync(require_subject)
            await uow.rollback()
        profile_class = ProfileClass(profile_value)
        if profile_class is not projected_profile:
            raise PermissionError("search_profile_projection_stale")
        return profile_class, authority_generation
```

The single SELECT observes subject state and exact deny predicate together.
The read transaction still ends before status admission; no subsequent SQL
writer is fenced by this task. Do not market this as a fix for the
personalization-A/search-B race or start/delete race.

- [ ] **Step 4: Run exact GREEN gates in Task 2 and retain raw results.**
- [ ] **Step 5: Review only this method and the new test module against this plan.**
- [ ] **Step 6: Hand back the diff and test evidence to ROOT. No commit is authorized.**

## Task 2: Finite ROOT-only gates

Before execution, ROOT reads the new module and fixture sources again if they
have changed. No command below is authorization to execute. The existing `.venv`
must work without synchronization or installation.

- [ ] **Define this wrapper in the required cwd.**

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp", PYTHONDONTWRITEBYTECODE="1")
child = subprocess.Popen(sys.argv[1:], start_new_session=True, env=child_env)
try:
    result = child.wait(timeout=180)
except BaseException:
    try:
        os.killpg(child.pid, signal.SIGKILL)
    except ProcessLookupError:
        pass
    child.wait(timeout=10)
    raise
raise SystemExit(result)
' "$@"
}
```

- [ ] **Deletion-denial and exact-scope gate.**

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_production_search_subject_read.py::test_exact_target_deletion_row_denies_regardless_state_or_ttl \
  tests/integration/search/test_production_search_subject_read.py::test_exact_scope_deny_does_not_block_unrelated_subject_or_operation
```

- [ ] **Stored-type and existing subject invariants gate.**

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_production_search_subject_read.py::test_noninteger_stored_generation_is_not_coerced \
  tests/integration/search/test_production_search_subject_read.py::test_ascii_numeric_input_canonicalized_by_affinity_remains_valid \
  tests/integration/search/test_production_search_subject_read.py::test_subject_scope_activity_and_projection_class_remain_required \
  tests/integration/search/test_search_status_answer_path.py::test_genuine_subject_projection_crosses_native_read_boundary
```

- [ ] **Guest and ordinary non-search compatibility gate.**

```sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_production_search_subject_read.py::test_installed_guest_only_identity_remains_explicit_none \
  tests/integration/test_personalized_conversation_workflow.py::test_guest_and_revoked_personalization_use_current_safe_projection \
  tests/integration/test_personalized_conversation_workflow.py::test_unsafe_identity_decisions_use_guest_without_profile_lookup \
  tests/integration/test_personalized_conversation_workflow.py::test_session_end_clears_language_prior
```

Expected GREEN: each selected test passes, all snapshots unchanged after the
read, and no handoff created. No broad suite, dynamic selection, provider smoke,
installed probe, build or migration creation is included.

## Self-review and exact remaining work

This complete small task modifies an actually called production method and
has behavioral SQL regressions; it is not unused scaffolding. The method's
signature, `run_sync` primitive return, profile comparison and rollback match
current source. Every proposed test/helper is supplied; all imported fixture
names exist in the read source. No test was run during authoring.

Still required for the approved binding-first slice: a bounded, exact-issued
context capture shared before personalization; production adapter consuming
that same capture; ordering before handoff/start; exact permit binding and
same-writer recheck; one-shot replay denial; cancellation/error/non-search/
turn/session cleanup; and explicit guest-only composition. Those need their own
complete integration task, not unchecked modifications during this task.

No capture registry is introduced here, so there is no new lifetime to clean
up or future process-lease proof to pretend has been implemented. Persistence,
restart authority and quiesce/deletion completion remain separate. The related
design now correctly states that an offline migration lease is a deployment
requirement; a schema downgrade cannot query a live producer.
