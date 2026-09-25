# Owner memory readers Task 3 brief

Read the full docs/superpowers/specs/2026-09-20-owner-memory-readers-design.md and
Global Constraints in its companion plan (first50 lines), not unrelated tasks.
Prerequisite: root accepts Task2 boundary types before production implementation.
Independent pending-action fixture/test preparation may start while review runs;
wait for root's approval message before adding snapshot production code.
Own only new
apps/core/src/tuntun_core/adapters/sqlcipher/owner_memory_snapshots.py and new
tests/integration/storage/test_owner_memory_snapshots.py. Other task files are read-only.
Write report to .superpowers/sdd/owner-memory-readers-task-3-report.md.
Root additionally proved the real admin-origin staged direct-delete fixture pattern
in owner-memory-pending-fixture-recipe.md. Read that source-verified recipe before
building pending-action tests; do not import ignored scratch as project test code.

Root-authorized source-proven ownership refinement: also own the narrow
apps/core/src/tuntun_core/adapters/sqlcipher/action_repositories.py lock handoff and
tests/integration/actions/test_action_repository.py. Read the normative design's
new source-proven correction and owner-memory-action-handoff-brief.md. No other
ownership expands; no repository/UoW shim may remain in the memory snapshot file.

## Task 3: Body-free candidates and exact pending facts

**Read:** `local_memory.py` scalar schema columns, `services/actions/proposals.py` (`reload_validated_in_uow`), `tuntun_contracts/actions.py:MemoryActionDraft`, existing async SQL facade and transaction tests. **Consumes:** Task 2 `MemoryPageBoundary`; existing public `MemoryReadMetadata`, `ActionProposalService`. Does not consume Task 1's new decisions.

**Produces:**

```python
@dataclass(frozen=True, slots=True)
class MemoryPendingFacts:
    pending_erasure: bool
    pending_lifecycle_actions: int
    next_change_at: datetime | None

def select_memory_candidate_rows(
    tx: UnitOfWorkProtocol, household_id: UUID, filters: MemoryFilter,
    boundary: MemoryPageBoundary | None, *, batch_size: int = 128,
) -> tuple[tuple[str, str], ...]: ...

async def load_memory_pending_facts_in_uow(
    uow: AsyncUnitOfWork, metadata: MemoryReadMetadata, *, now: datetime,
    action_proposals: ActionProposalService,
) -> MemoryPendingFacts: ...
```

- [ ] Add real SQL tests in `test_owner_memory_snapshots.py` for 128-row batching, equal creation timestamps ordered by UUID text, strict keyset boundary, household/active/unrevoked/nondeleted joins, and immutable scalar worker results. Validate `type(result) is tuple`, each row exactly two strings; reconstruct strict UUID/time outside `run_sync`. Observe SELECT projections to prove no `content_json`/reason/claim or hidden receipt fields are selected by scalar queries.

- [ ] Add pending tests: zero/64/65 exact distinct counts; replace versus delete; create excluded; old version/wrong target/wrong household/nonpending/expired excluded; equality at creation included and at expiry excluded; future creation boundary captured without counting. Two namespaces with the same UUID count twice. More than 128 stale/direct candidates before a qualifying one must not truncate the count. Use real authenticated staged direct-action envelopes, including an actor different from target, and persisted indexed/envelope contradiction failures.

- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py -q`; expect the absent snapshot module/functions.

- [ ] Implement body-free candidate SQL with only `(memory_id, created_at)`, same-household target join, `m.deleted_at IS NULL`, `s.active=1`, `s.revoked_at IS NULL`, ascending canonical `m.created_at,m.memory_id`. Apply strict keyset parameters; push down only safe stable filters (profile/kind/creation/expiry/sensitivity band). Do not exclude future-created/updated records in SQL in a way that loses their future eligibility boundaries; the canonical authorization handles those candidates. Candidate SQL is not an authority evaluator.

  Keyset SQL shape:

  ```sql
  SELECT m.memory_id,m.created_at
  FROM memory_records m JOIN subjects s
    ON s.id=m.subject_id AND s.household_id=m.household_id
  WHERE m.household_id=? AND m.deleted_at IS NULL
    AND s.active=1 AND s.revoked_at IS NULL
    AND (m.created_at>? OR (m.created_at=? AND m.memory_id>?))
  ORDER BY m.created_at ASC,m.memory_id ASC LIMIT ?
  ```

  Omit the final keyset predicate for a null boundary. Bind safe filter values, never interpolate request values into SQL.

- [ ] Implement exact pending memory-proposal scalar queries using `proposal_id,household_id,subject_id,target_memory_id,expected_memory_version,status,operation,created_at,expires_at`; require exact record household/subject/ID/version, pending replace/delete, and non-expired. Validate selected fields strictly. Count only `created_at <= now < expires_at`; future-created otherwise matching rows contribute creation boundaries. Counted rows contribute expiry boundaries. Do not read content/reason/provenance, and do not infer pending work from the record body.

- [ ] Select IDs of pending non-expired direct `memory.delete` actions for exact household/resource type `memory`/resource ID, in bounded batches including future-created rows. Call the injected service's `reload_validated_in_uow` for each ID; revalidate exact returned typed fields after await. `StagedActionProposal.validated.draft` is the draft; its fields are `subject_id`, `memory_id`, and **`expected_version`**, whereas the memory-proposal SQL column is **`expected_memory_version`**. Require exact delete shape and authenticated/indexed scope consistency. Different valid draft target subject/version is excluded; indexed `subject_id` is the actor and must not be compared to target. Reload authenticates the encrypted deletion draft; it may read its encrypted envelope, but never memory/proposal `content_json`.

- [ ] Accumulate exact distinct namespace/ID pairs, pending erasure from either deletion source, and earliest future creation/expiry. Fail on the 65th qualifying distinct item; never saturate or substitute zero. Do not count approve/edit-approve/reject ceremonies, pre-materialization `memory.propose`, exports, or current proposal-targeting `memory.expire` a second time. Keep one transaction consistent and no arbitrary raw-row cap. Return only strict immutable safe facts; caller must have obtained BODY/OPAQUE before invoking this function.

- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_memory_snapshots.py tests/integration/storage/test_async_transactions.py -q`; expect pass. Verify rollback/no DML and existing worker allowlist behavior. Review pending authenticity/count/time evidence before Task 4 consumes it.
