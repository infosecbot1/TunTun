# Local mutation capture integration

ROOT adopts the embedded Step6c now for its exact single Python file. This overrides only the source-only sequencing hold, not fullslice acceptance. Required cwd /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition. Production migration+all readers/writers now implemented with351focusedPASS and independent scoped review PASS. Shared-owner worker edits separate14files; do not edit those. Qualified standalone capture helper stays unchanged.

Scope: tests/integration/search/test_search_status_mutations.py only plus report .superpowers/sdd/search-local-capture-implementation-report.md.
Beforeimage saved .superpowers/sdd/local-capture-before/tests/integration/search/test_search_status_mutations.py; SHA7426eb559f661304cf2ed93f88b395b51fadce5f77f7c1ae159a20bf263b297f.
ROOT fresh baseline23314e: positive allocation test fails at intended genuine start with search_subject_binding_required;1fail/1warning0.67s; no cleanup failure. ROOT owns ALL runtime. SOURCE-EDIT ONLY: no imports/test/format/lint/Gitwrites/dependencies/network/native/installed/robot/VPN. Use apply_patch, preserve other edits. Implement exact real capture and retained originals,29asyncwith statements30owners, positive assertion adds exact authenticated sidecar. Keep other denied/alltable/financial checks. No copied subject/context, fakecompletion, manual tracker reset, failure swallowing or helper rewrites. Write source report/hash/self-review/unrun gates and stop.

Embedded complete source requirements (old sequencing hold superseded above):

### Step 6c: Complete local mutation-owner conversion (gap1)

SOURCE ONLY, not a module dispatch. Revalidated local mutation module SHA256
7426eb559f661304cf2ed93f88b395b51fadce5f77f7c1ae159a20bf263b297f and
implemented tests/fixtures/search_subject_capture.py SHA256
9d7893e0021d07e3e3c4c2398810fe92876d230e50ff32fdd7e423045ce00329.
Consume this implemented helper, not the earlier appendix's proposed helper.
ROOT's separate support-only acceptance does not activate durable starts.

In tests/integration/search/test_search_status_mutations.py replace the two
existing collection/context imports as shown and add the remaining imports.
Iterator and contextmanager have no remaining use after this local conversion:

~~~python
from collections.abc import AsyncIterator, Callable
from contextlib import asynccontextmanager

from tuntun_core.adapters.sqlcipher.async_unit_of_work import AsyncUnitOfWork
from tuntun_core.services.search.subject_binding import SearchSubjectSnapshot

from tests.fixtures.search_subject_capture import search_subject_capture
~~~

Replace the local _Owner and _owner bodies (current101–148) completely:

~~~python
@dataclass(frozen=True, slots=True)
class _Owner:
    handoff: _OperationHandoff
    record: _Record
    repository: SqlSearchStatusRepository
    clock: FakeClock
    start: SearchStatusStartPermit
    originals: list[AsyncUnitOfWork]
    subject: SearchSubjectSnapshot


@asynccontextmanager
async def _owner(
    database: _Database,
    budget_evidence: BudgetEvidenceService,
    *,
    household_id: UUID | None = None,
) -> AsyncIterator[_Owner]:
    admission = SessionAdmission(
        household_id or uuid4(), uuid4(),
        context_session_id=uuid4(), one_turn_context=False,
    )
    tracker = PrivacyOperationTracker(None, max_turns=2)
    clock = FakeClock(_NOW)
    bridge = _SearchStatusBridge(process_epoch=database.process_epoch, clock=clock)
    bridge._configure_process_binding(
        _SearchProcessBinding(
            lease=database.process_lease,
            factory=database.factory,
            database=database.path,
            epoch=database.process_epoch,
        )
    )
    repository = SqlSearchStatusRepository(
        budget_evidence=budget_evidence, clock=clock, status=bridge._worker_facet()
    )
    originals: list[AsyncUnitOfWork] = []
    # Inline in the test task. No manual admission or private slot reset.
    async with search_subject_capture(
        database, clock, bridge, tracker, admission, originals=originals
    ) as capture:
        assert capture.context is not None and capture.subject is not None

        def resolve(turn_id):
            active = capture.sessions.active
            return active if active is not None and active.turn_id == turn_id else None

        handoff = _OperationHandoff(
            tracker, resolve, _UnusedResources(), _UnusedResources(),
            status=bridge, uow_factory=_forbidden_receipt_factory,
            status_repository=repository,
        )
        record = handoff.begin(admission.turn_id, provider_context=capture.context)
        capture.record = record
        yield _Owner(
            handoff, record, repository, clock, handoff.status_start(record),
            originals, capture.subject,
        )


def _owned_original(database: _Database, owner: _Owner) -> AsyncUnitOfWork:
    original = database.factory()
    owner.originals.append(original)
    return original
~~~

The implemented helper retains setup originals separately, preserves a primary
exception and owns actual provider/session teardown. This local owner never
calls handoff.finish, produces cleanup receipts or erases a pending status slot.

Exact caller changes, restricted to this module:

- Replace "original = database.factory()" with
  "original = _owned_original(database, owner)" in _commit257, _reject295,
  _rollback432, test_worker_of_other_real_transaction_cannot_allocate510 and
  test_zero_affected_rows_rolls_back_original_attempt1060. These are all five
  existing explicit allocations bound to this owner's permit. Do not relabel the
  nested other_database.factory() original as this owner's authority.
- In _install and _assert_status, replace their
  "async with database.factory() as original:" with
  "async with _owned_original(database, owner) as original:".
  Keep real commit/row assertions unchanged.
- Standalone _snapshot(database) and adversarial SQL setup retain their actual
  factory/context paths. Factory-active-owner/lock/quarantine checks still apply
  through capture close and the shared database finalizer.

Exactly29 "with _owner(" statements contain30 owner invocations. Change only
their statement keyword to "async with", retaining arguments, nesting and every
body/assertion. Current source lines:

~~~text
387 405 449 475 491 505 541 550 571 598 630 683 702 717 747
767 786 804 844 882 893 917 939 963 1002 1044 1096 1140 1159
~~~

The sibling-owner statement becomes:

~~~python
    async with (
        _owner(database, budget_evidence) as first,
        _owner(database, budget_evidence) as owner,
    ):
~~~

Keep the same-household second owner550 nested. Its real profile is setup before
_reject takes its no-write snapshot; do not use a guest or reuse the first context.

Add this complete authenticated no-write assertion helper. Custom binding
objects never cross the native worker-result boundary:

~~~python
async def _assert_binding(database: _Database, owner: _Owner, key: SearchOperationKey) -> None:
    before = await _snapshot(database)

    def verify(tx: UnitOfWorkProtocol) -> None:
        changes = tx.exec_driver_sql("SELECT total_changes()").scalar_one()
        bound = owner.repository._subject_bindings.require(
            tx, key=key, turn_id=owner.start._turn_id,
            admitted_at=owner.start._admitted_at,
        )
        assert bound.key == key
        assert bound.turn_id == owner.subject.turn_id == owner.start._turn_id
        assert bound.kind == owner.subject.kind == "verified"
        assert bound.subject_id == owner.subject.subject_id
        assert bound.generation == owner.subject.subject_authority_generation
        assert bound.profile_class is owner.subject.profile_class
        assert bound.process_epoch == database.process_epoch
        assert bound.admitted_at == owner.start._admitted_at
        assert tx.exec_driver_sql(
            "SELECT COUNT(*) FROM search_operation_subject_bindings WHERE operation_id=?",
            (key.operation_id.bytes,),
        ).scalar_one() == 1
        assert tx.exec_driver_sql("SELECT total_changes()").scalar_one() == changes

    original = _owned_original(database, owner)
    async with original:
        await original.run_sync(verify)
        await original.commit()
    assert original.terminal_release_complete
    assert original.transaction_outcome.state == "committed"
    assert original.transaction_outcome.exit_complete
    assert await _snapshot(database) == before
~~~

Replace only the positive allocation test401–421 with this complete body. The
expected sidecar write is paired with exact authenticated new-row and no-write
read assertions. Denied/rollback cases retain their all-table equality unchanged.

~~~python
async def test_real_admitted_start_allocates_once_and_selection_is_read_only(
    database, budget_evidence,
):
    async with _owner(database, budget_evidence) as owner:
        await _install(database, owner)
        before = dict(await _snapshot(database))
        key = await _start(database, owner)
        assert key == SearchOperationKey(owner.start._household_id, owner.start._operation_id, 1)
        await _assert_status(
            database, owner, key, revision=0, phase="starting", transitioned_at=_NOW
        )
        after = dict(await _snapshot(database))
        for table in before.keys() - {
            "search_status_household", "search_status_current",
            "search_operation_subject_bindings",
        }:
            assert after[table] == before[table]
        assert before["search_operation_subject_bindings"] == ()
        assert len(after["search_operation_subject_bindings"]) == 1
        await _assert_binding(database, owner, key)
        next_permit = _mutation(owner)
        assert next_permit._key == key and next_permit._expected_revision == 0
~~~

Future finite gate under the existing180-second wrapper, only after whole-plan
adoption/migration activation; no command is authorized by this source edit:

~~~sh
bounded .venv/bin/pytest -p no:cacheprovider -q \
  tests/integration/search/test_search_status_mutations.py
~~~
