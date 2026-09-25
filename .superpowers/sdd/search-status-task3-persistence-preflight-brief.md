# Search Status Task 3 — read-only persistence implementation preflight

2026-09-22. SOURCE-ONLY. This is a bounded dependency/ownership check, not a code
release. Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Task1B author owns contracts and sole Python/SQL runtime. Task2 author owns only
new lifecycle module/test scaffolds with no runtime. You may read sources with
shell rg/sed/cat/hash/Git-read commands; no Python/SQL/app import/Node, tests,
Alembic commands, network/browser/listener/device/provider/install/Git mutation.
Only edit .superpowers/sdd/search-status-task3-persistence-preflight.md using
apply_patch. No further agents. Do not alter plan, production, tests or migrations.

## Bounded question

Determine the exact current migration parent, real historical source scan/
verification and deletion/recovery writer dependencies needed for planned Task3.
The plan requires real source-coupled index maintenance/restart cleanup but its
listed owned paths may omit writer paths. Find concrete missing ownership or
interface details BEFORE implementation. This is not a broad architecture audit.
Return smallest exact path additions with source lines, not speculative refactors.

## Planned Task3

Create:
- apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
- apps/core/migrations/versions/search_status_lifecycle.py
- tests/integration/search/test_search_status_persistence.py

Modify:
- apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py
- apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py
- apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py
- apps/core/src/tuntun_core/services/transactions/protocols.py

Repository interfaces:
install_legacy_index_in_uow(uow: UnitOfWorkProtocol) -> None
start_in_uow(uow, *, household_id: UUID, operation_id: UUID, turn_id: UUID,
context_session_id: UUID, admitted_at: datetime) -> SearchOperationKey
transition_in_uow(uow, *, key: SearchOperationKey, expected_revision: int,
phase: SearchOperationPhase, validation_entered: bool) -> int
select_in_uow(uow, *, household_id: UUID) -> SearchStatusEvidence | None

SearchStatusEvidence is frozen and includes exact operation key or legacy route
key, current revision/phase, nullable legacy validation evidence, optional
route/reservation/SearchReceipt/decision-audit source IDs and verified recorded
times. References only, no copied costs/content. Integrity/coverage failure raises
typed SearchStatusSourceUnavailable, never None-as-corruption.

New revision ID search_status_lifecycle_v1 must use actual then-current released
head; no guessed numeric parent or second head. Inspect graph statically only;
implementation must revalidate again when sole migration ownership is released.

Required historical tests/use:
legacy ties, reversed settlement order, latest no-receipt settled route, orphan
receipt, malformed route, missing coverage marker, interrupted installation and
two-household isolation. Real persisted contracts and ledger proof, not populated
DTO rows. Legacy order is (issued_at UTC, canonical route UUID bytes), with no
synthetic legacy admission sequence.

Installation under quiesced admissions/single writer verifies exact source
key-to-ID, route-receipt/reservation/call/settlement/household relationships before
coverage complete. None means exhaustive verified empty only. Start/sequence
allocation in one UoW; transitions CAS exact household/operation/sequence/revision.
No late old writer may replace the latest pointer.

Index entries are maintained in real source route release/deletion and receipt/
source lifecycle transactions. Source removal never deletes audit chain rows.
New instrumented summary bounded to current/latest per household; source-coupled
legacy rows remain eligible. Terminal direct subject/session linkage is minimized.
No standalone TTL, migration/backfill/repair in GET, guessed historic events,
household assignment from current owner, or ignored malformed/orphan records.

Restart preserves durable validation marker/booked costs, performs existing
owned cleanup, never replays provider or recreates citations. Pending operation
interruption before mode decision must eventually get its real minimized failure
audit under Task4 approved source contract before terminal publication.

## Existing authority gate

Major audit-lineage/version/retention policy remains UNAPPROVED (Gate B). No
retained sidecar, audit-only source row or fabricated proof may evade it.
Identify any Task3 sub-requirement that actually depends on that contract;
do not propose a permanently incomplete substitute or claim full Task3 closure.

## Deliverable

Compact table of (obligation -> actual current producer/repository function ->
exact path/line -> needed owned modification or missing interface).
Include statically observed migration graph/head evidence, real scratch-test
fixture sources, startup/install/recovery ownership, source removal/receipt
writers, and exact external/major authority dependencies.
Separate facts from proposed minor internal changes. If an interface is insufficient,
give the minimal concrete correction and why; no implementation/code generation.
No need duplicate full project plan or Task1/Task2 histories.
