# Task 3 repository blueprint preparation — source-only

2026-09-22. This is design preparation, NOT source/migration/runtime release.
Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Read this brief first and the complete search-status-task3-persistence-preflight.md
(SHA dfe2fea8adf2b6cf4b27c13c4839cc9c02a6ba97b6a2f64b06f650bd45d64dc7),
then the relevant controlling search-status-design-draft.md sections. Root already
adopted the bounded producer/source-coupling scope additions as required work,
but has NOT selected settled-route deletion or Gate B policy. The parallel
lifecycle audit owns that decision evidence; do not duplicate it.

## Assignment

Produce one implementation-ready blueprint for the source-independent Task 3
foundation: exact SQL schema/constraints and immutable evidence shape, sequence
and CAS semantics, coverage install algorithm, source verification interfaces,
producer binding transaction seams, and real synthetic fixture/test matrix.
Distinguish implementable foundation from required deferred Gate B recovery,
settled-source deletion and actual producer integration. Do not shrink Task 3
acceptance or propose a permanently unavailable subset as delivery. Keep the
complete writer/consumer end state explicit. Identify any unavoidable design
choice for root, rather than silently inventing policy.

Required details: exact nullable legacy/new key discrimination; exhaustive-empty
versus corrupt/incomplete selection; original issue-time/UUID-byte legacy order;
future new-sequence selection and prior latest replacement only after owned
terminal cleanup; bounded legacy pages with rollback/coverage proof; exact
source IDs and real ledger verifier reuse; no duplicated costs or content;
atomic reservation/route/receipt binding; no observer repair or guessed lineage;
restart ordering with existing budget cleanup and readiness. For any additional
path beyond the preflight list, name why it is necessary; avoid generic abstractions.
Re-read current static migration graph, but create no migration and run no Alembic.
The accepted working-tree head is 0022_owner_approval_evidence only if confirmed;
untracked is not unaccepted, and 0014 is merely the last Git-tracked revision.

Task 2 is being implemented independently; use its public key/phase contract from
search-status-task2-publication-blueprint.md, not its in-progress source bytes.
Its process revision, durable revision and household sequence are distinct.

## Authority and output

Read-only source inspection only. No Python, application imports, tests, SQL,
Ruff/mypy/Node, installs/network/browser/listener/SSH/VPN/Reachy/providers/native
capture/installed DB/Keychain/credentials or Git writes. Task 2 owns Python/SQL.
Use apply_patch to write ONLY
.superpowers/sdd/search-status-task3-repository-blueprint.md.
Return concise status, artifact hash, concrete unresolved choices. No reviewer
or child agent dispatch. Existing dirty tree must be preserved.

## Full Task 3 requirements (not execution permission)

## Task 3: Durable operation/index, authentic historical selection and recovery

**Files:** Create `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`, `apps/core/migrations/versions/search_status_lifecycle.py`; modify `apps/core/src/tuntun_core/adapters/sqlcipher/migrations.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/unit_of_work.py`, `apps/core/src/tuntun_core/adapters/sqlcipher/async_unit_of_work.py`, `apps/core/src/tuntun_core/services/transactions/protocols.py`; test `tests/integration/search/test_search_status_persistence.py`.

**Interfaces:** `SqlSearchStatusRepository.install_legacy_index_in_uow(uow: UnitOfWorkProtocol) -> None`; `start_in_uow(uow, *, household_id: UUID, operation_id: UUID, turn_id: UUID, context_session_id: UUID, admitted_at: datetime) -> SearchOperationKey`; `transition_in_uow(uow, *, key: SearchOperationKey, expected_revision: int, phase: SearchOperationPhase, validation_entered: bool) -> int`; `select_in_uow(uow, *, household_id: UUID) -> SearchStatusEvidence | None`. Define frozen `SearchStatusEvidence` in this repository with exact operation key or legacy route key, current revision/phase, nullable legacy validation evidence, optional route/reservation/SearchReceipt/decision-audit source IDs and verified recorded times. It contains references, not copied costs or content. Raise typed `SearchStatusSourceUnavailable` on integrity/coverage failure, never return `None` for corruption.

- [ ] Before touching migration source, the sole writer reads the then-current actual migration graph and records its head in the implementation evidence. Use exact new filename above and revision ID `search_status_lifecycle_v1`; its `down_revision` must be the actual released head. A second head or active concurrent migration writer stops this task. No guessed numeric migration or fabricated parent is supplied by this draft.
- [ ] Add scratch-storage tests for legacy ties, reversed settlement order, latest no-receipt settled route, orphan receipt, malformed route, missing coverage marker, interrupted installation and two-household isolation. Assert `(issued_at, UUID bytes)` display selection and `admission_sequence is None` for legacy records. Use real persisted source contracts/ledger proof, not hand-populated DTO rows.
- [ ] Run `.venv/bin/python -m pytest tests/integration/search/test_search_status_persistence.py -q -m "not live_cloud and not reachy_hardware"`; require red on missing repository/migration behavior.
- [ ] Implement migration and bounded index installation under quiesced admission/single-writer ownership. Verify exact key-to-ID, route-to-receipt, reservation/call/settlement/household links before setting coverage complete. `None` means exhaustive verified empty only. Sequence allocation and start row are one transaction. CAS transitions require household+operation+sequence+revision equality. A late old writer cannot replace the latest pointer.
- [ ] Link index maintenance to actual route release/deletion and receipt/source lifecycle transactions. Use new admitted sequence only after coverage installation, retaining legacy eligibility. Terminal direct subject/session linkage is minimized; source-coupled deletion never erases audit chain rows. Audit-only source rows are added only after Gate B/Task 4.
- [ ] Add restart tests that preserve durable validation marker and exact booked costs, run owned pending cleanup, never replay provider work, never recreate a citation registry, and never reset an expected-but-missing source to empty. An admitted operation interrupted before its decision is finalized is an actual interrupted operation, not a reconstructed historical no-web decision; recovery must produce its real minimized failure audit under Task 4's approved source contract before terminal publication.
- [ ] Re-run the persistence tests; require PASS. Review all migration/recovery writes are outside GET and admitted pending-work lifetime uses the existing owned recovery mechanism, not an arbitrary terminal summary TTL.
