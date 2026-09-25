# Owner Overview Task 1 brief

## Global Constraints

- Root has fully read/self-reviewed this plan and `docs/superpowers/specs/2026-09-21-owner-overview-read-design.md` before task-by-task source authorization.
- Workdir: `/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.
- No new fields/routes/dependencies/migrations/authority/visibility/retention changes.
- Preserve public Overview counts 0..16, 0..16, 0..128 and active ≤ total, including browser zero acceptance.
- Total means retained household subject rows; active means active/non-revoked. No inactive detail disclosure or deleted-subject reconstruction.
- Consent health is review attention: granted/revoked/missing/not_yet_valid => ok; expired/authority_changed => needs_attention; corrupt/incomplete source => unavailable failure.
- Pending means owner-console prepared operations only. Count coherent unexpired open plus all unresolved external_pending, including old sessions and elapsed preparation expiry; no actionability promise.
- SQL source and both reader auth checks share the same rollback-only UoW. No commits, reconciliation writes, label/draft decryption or live calls.
- Reader checks consent/preparation/session time boundaries after awaited work and full exit. It does not promise an atomic snapshot through the subsequent ordinary route-auth await or HTTP delivery.
- Preserve all accepted work and beforecopies. Use apply_patch; no Git writes, installs, network, browser, listeners, installed database, credentials or process discovery.
- Task 1 selector and Task 2 reader have disjoint file ownership and may be authored in parallel against the fixed transfer interface. Task 2's initial behavioral RED must use only its own minimal unimplemented callable seam, without importing/running Task 1 while that production file is being edited. Task 2 integration tests wait for root's explicit Task 1 production-freeze handshake; any later Task 1 edit requires stopping dependent tests first. Task 3 waits for both Task 1/2 review gates. Every task still requires behavioral RED/GREEN, self-review and independent Spec/Quality review; parallel authoring is not acceptance.
- Root separately owns the two-file existing TS overview decoder parity change. Require its accepted evidence at integration; do not edit its files here.
- Coordinate `bootstrap/owner_read_views.py` and shared fixture ownership with any concurrent approval-reader increment. Never test actively edited shared files.
- Installed owner-app assembly remains separate unfinished work.


## Task 1: Bounded metadata snapshot

**Files:**

- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- Create `tests/integration/storage/test_owner_overview_snapshots.py`.

**Interfaces:** frozen slotted `OverviewSubject(subject_id: UUID, profile_class: ProfileClass, active: bool)` and `OverviewSnapshot(subjects: tuple[OverviewSubject, ...], pending_operation_count: int, next_operation_change_at: datetime | None)` outside the worker. `OverviewSubjectData = tuple[UUID, str, bool]`; `OverviewSnapshotData = tuple[tuple[OverviewSubjectData, ...], int, datetime | None]`. `select_owner_overview(tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime) -> OverviewSnapshotData`; `overview_snapshot_from_data(data: OverviewSnapshotData) -> OverviewSnapshot` reconstructs after `run_sync`. Validate exact tuple shapes, at most 16 subjects, exact UUID/bool, canonical non-Guest ProfileClass, pending 0..128 and optional exact UTC boundary. No worker allowlist changes.

- [ ] Capture exact new-file absence/baseline with root. Read the design's complete scope/validation rules, existing `owner_metadata_snapshots.py`, `owner_auth_repositories.py:_expire_stale_prepared/_claim_matches_prepared`, migrations 0008/0015, and executor/finalization paths. Do not call expiry or lock/execute methods from selection.
- [ ] Establish tests with actual `migrated_database`; reuse `test_owner_metadata_views.runtime` as fixture alias `metadata_runtime` and `_profile` for scoped subject rows. Use `test_prepared_expiry._insert_pair` as the exact preparation construction reference, but create a new local `_prepared_pair` taking this fixture's household/owner/session/clock so no fixed foreign fixture identity leaks into the test. For external cases use actual action proposal/prepared/claim insert repository paths with synthetic encryption; GET itself must not select those ciphertext fields.
- [ ] Write behavioral RED after introducing only the callable seam: one real owner and one inactive subject must produce total 2, active 1, no pending operations. Test directly in a real factory UoW and roll back:

```python
async def test_real_household_totals_do_not_decrypt(metadata_runtime, monkeypatch):
    from tuntun_core.adapters.sqlcipher.owner_overview_snapshots import (
        overview_snapshot_from_data, select_owner_overview,
    )
    from tuntun_core.adapters.sqlcipher.profile_crypto import ProfileCrypto
    from tests.integration.storage import test_owner_metadata_views as support

    rt = metadata_runtime
    support._profile(rt, active=0, revoked=rt.clock.now())
    def forbidden(*args, **kwargs):
        raise AssertionError("overview must not decrypt profile labels")
    monkeypatch.setattr(ProfileCrypto, "open_display_label", forbidden)
    async with rt.factory() as uow:
        data = await uow.run_sync(
            lambda tx: select_owner_overview(tx, rt.household, rt.clock.now())
        )
        result = overview_snapshot_from_data(data)
        await uow.rollback()
    assert len(result.subjects) == 2
    assert sum(row.active for row in result.subjects) == 1
    assert result.pending_operation_count == 0
    assert result.next_operation_change_at is None
```

- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -q`; record behavioral failure, not import failure alone.
- [ ] Implement strict local canonical UUID/UTC/int parsers and immutable snapshots. Use these concrete primitives:

```python
def _uuid(value: object) -> UUID:
    if type(value) is not str:
        raise ValueError("owner_overview_uuid_invalid")
    result = UUID(value)
    if str(result) != value:
        raise ValueError("owner_overview_uuid_invalid")
    return result

def _stored_time(value: object) -> datetime:
    if type(value) is not str:
        raise ValueError("owner_overview_time_invalid")
    result = parse_utc_storage(value)
    if utc_storage(result) != value:
        raise ValueError("owner_overview_time_invalid")
    return result

def _earliest(values: tuple[datetime | None, ...]) -> datetime | None:
    present = tuple(value for value in values if value is not None)
    return min(present) if present else None
```

- [ ] Select the seven subject metadata columns stated in the design with household predicate, deterministic id order and LIMIT 17. Validate every returned row before reducing, including active/revoked/time/class coherence; reject overflow instead of trimming. Return no raw rows, ciphertext or subject labels.
- [ ] Implement candidate scope with LEFT JOINs rather than scope-erasing INNER JOINs. The WHERE/order/bound structure is:

```sql
FROM prepared_mutations AS pm
LEFT JOIN action_proposals AS p ON p.id=pm.proposal_id
LEFT JOIN admin_sessions AS s ON s.id=pm.admin_session_id
LEFT JOIN action_execution_claims AS c ON c.id=pm.claim_id
WHERE (pm.state IS NULL OR pm.state NOT IN ('executed','expired'))
  AND (p.household_id=? OR s.household_id=? OR p.id IS NULL OR s.id IS NULL)
ORDER BY pm.id
LIMIT 4097
```

  Select explicit aliases for prepared id/session/proposal/idempotency/state/creation/expiry and nullable grant/claim/provider/receipt/executed metadata; proposal id/household/subject/session/admin_session/origin/idempotency/status/creation/expiry/execution_receipt; retained session id/household/subject; claim id/proposal/grant/provider/state/receipt/creation/sent/finished. Use `EXISTS` metadata predicates for any claim/receipt on an open proposal. No `SELECT *`, commitments, ciphertext, wrapped DEKs or display fields. Reject >4096 source rows, validate all selected rows and every join/binding per design, then reject >128 actual counted operations.
- [ ] Preserve external completion interval: for open require pending/no claim/no receipt; for external-pending validate claim binding/closed state/coherence and permit executed proposal with matching succeeded-claim receipt while prepared finalization remains pending. Never count claim success as prepared completion. Add a fixture that pauses between actual external completion and `_finalize_external` to prove this state is real.
- [ ] Reuse `services.actions.claims.ActionExecutionClaim` for the scalar claim validation. Construct it from the selected canonical IDs, provider/state and parsed nullable timestamps/receipt; its existing `__post_init__` validates six-state coherence. Add cross-row equality and no-future-observation checks only. Do not duplicate its state-shape table or treat its construction as authenticated claim authority.
- [ ] Cover real revocation/deletion closure: both revoked terminal claim states allow pending OR expired proposal with no receipt while prepared remains external_pending. Actual revocation handler/executor can leave proposal pending; actual profile-deletion inventory closure expires it. Use real claim disposal and at least one actual inventory-closure helper witness, not only hand-written state updates. Other non-succeeded states still require pending; succeeded requires exact executed/receipt linkage. Root's source-backed correction is in the formal design.
- [ ] Add a deterministic writer-backed chronology test using actual `MutationCoordinator.prepare` and actual `ActionProposalService.stage_in_uow`, with the mutable injected clock advanced by one second immediately before real staging (the wrapper delegates without replacing its result). Query persisted prepared/proposal metadata and assert `prepared.created_at < proposal.created_at`; choose a mapped proposal lifetime beyond `_MAX_PREPARED_LIFETIME` and assert `prepared.expires_at < proposal.expires_at`. Advance observation past staging but before preparation expiry; selector must count one. Advance to preparation expiry; it must count zero. No sleep or frozen-clock-only proof. Validate each own created/expiry interval and `prepared.expires_at <= proposal.expires_at`, never cross-order the creation timestamps or require proposal creation before preparation expiry. Add canonical zero-UUID parser/metadata cases to prove this selector adds no blanket nonzero restriction; source foreign-key and existing auth constraints still apply normally.
- [ ] Add exact source cases: 0/1/16/17 subjects; active/inactive and foreign household; malformed UUID/time/class/lifecycle; 0/128/129 counted operations; 129 elapsed-open with zero count; 4096/4097 inspection boundary; foreign linked rows excluded; missing proposal/session, cross-household disagreement, wrong origin/session/idempotency/subject, malformed state/expiry fail; current and old/revoked session operations included; open at exact expiry excluded; external pending past expiry and completed-claim interval counted; terminal preparations excluded. Corruption tests use isolated synthetic rows/constraint-disable fixtures only, restore settings in finally and never weaken production schema.
- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_prepared_expiry.py -q`, then `.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py tests/integration/storage/test_owner_overview_snapshots.py` and matching `ruff format --check` paths. Run `.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- [ ] Self-review then submit the exact two-file before-relative packet for independent Spec/Quality review. Freeze the snapshot interface before Task 2.


## Report and ownership

Only the two new Task1 paths are source-authorized. Report .superpowers/sdd/owner-overview-read-task-1-report.md with actual RED/GREEN, statics, final hashes and remaining concerns; freeze for independent review. No Git writes. Read the formal design in full for exact state/scanning/auth boundaries. Task2/3 source remain unauthorized.
