# Owner Overview Task 2 brief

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


## Task 2: Canonical consent and actual-authority reader

**Files:**

- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py`.
- Create `tests/integration/storage/test_owner_overview_views.py`.

**Interfaces:** `SqlOwnerOverviewReader` constructor keywords household_id/async_uow_factory/clock/authority/consents exactly as the design; method `overview(context: OwnerRequestContext) -> OverviewView`. Consumes Task 1 `OverviewSnapshotData` from `run_sync`, reconstructs exact records via `overview_snapshot_from_data`, and uses canonical `ConsentLatestAssessment`, `applicable_consent_purposes`, `ConsentService.assess_latest_in_uow`.

- [ ] Reuse actual `test_owner_metadata_views.runtime` and `test_owner_consent_views._service/_receipt` fixtures, not always-success authority spies. Define a local `_reader(rt)` constructing the new class from `rt.household`, `rt.factory`, `rt.clock`, `rt.service`, and `_service(rt)`. No production-container dependency is needed for this household SQL reader.
- [ ] Write RED demonstrating legitimate optional missing/revoked consent is healthy while an expired signed grant needs review:

```python
async def test_review_health_does_not_require_optional_grants(metadata_runtime):
    rt = metadata_runtime
    reader = _reader(rt)
    assert (await reader.overview(rt.context)).consent_health == "ok"
    consent_support._receipt(rt, rt.owner, granted=False)
    assert (await reader.overview(rt.context)).consent_health == "ok"
    rt.clock.current += timedelta(seconds=1)
    consent_support._receipt(
        rt, rt.owner, created_at=rt.clock.now()-timedelta(microseconds=1),
        expires_at=rt.clock.now(),
    )
    assert (await reader.overview(rt.context)).consent_health == "needs_attention"
```

  Import `test_owner_consent_views as consent_support` and `timedelta`; the actual metadata Clock inherits `_MutableClock.current`, so the assignment shown is the real clock field. Receipt times make the last decision genuinely latest; never overwrite immutable history to arrange health.
- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_views.py -q` and record the behavior failure. Implement exact context/principal/session-window/household/type checks and service.require_uow_factory. Canonical assessment reduction is:

```python
attention = False
boundaries: list[datetime] = []
for subject in snapshot.subjects:
    if not subject.active:
        continue
    for purpose in applicable_consent_purposes(subject.profile_class):
        assessment = await self._consents.assess_latest_in_uow(
            identity_uow, subject.subject_id, purpose, observed_at
        )
        if type(assessment) is not ConsentLatestAssessment:
            raise TypeError("owner_overview_consent_invalid")
        assessment.__post_init__()
        if assessment.state not in {
            "granted", "revoked", "missing", "not_yet_valid", "expired", "authority_changed"
        }:
            raise ValueError("owner_overview_consent_invalid")
        attention |= assessment.state in {"expired", "authority_changed"}
        if assessment.next_change_at is not None:
            boundaries.append(_utc(assessment.next_change_at))
health = "needs_attention" if attention else "ok"
```

  Require `assessment.observed_at == observed_at` and exact UTC timestamps in `observed_at`/`next_change_at`; `latest_receipt`, state and boundary coherence are checked by `ConsentLatestAssessment.__post_init__`; additionally validate any non-null exact ConsentReceipt against the requested subject/purpose and installed household. Retain all purposes even after attention becomes true. Pure validation may be local; do not duplicate receipt authentication/guardian logic or call private display projection in another reader.
- [ ] Implement exact sequence: auth time after lock → real require_current_in_uow → observed time → selector → all consent assessments → same-UoW terminal auth → time/session/boundary checks → rollback → full exit → synchronous final time/context/boundary/strict model reconstruction. Build `OverviewView(generated_at=observed_at, profile_count=len(snapshot.subjects), active_profile_count=sum(row.active for row in snapshot.subjects), consent_health=health, pending_operation_count=snapshot.pending_operation_count)`. Every auth result must be exact unchanged OwnerRequestContext. All time samples nondecreasing; publication must precede minimum consent/preparation boundary and session expiry. Cancellation propagates; route maps source errors unavailable. Do not add new global sole-owner semantics.
- [ ] Test all six signed consent states, adult7/child8 applicability, inactive subjects excluded from assessments but included in total, corrupt receipt despite another attention row, foreign scope, zero-active inconsistency, exact session/credential/generation/profile revocation, mismatched factory/context, and no SQL writes/decryption (trap commit, ProfileCrypto label/traits, prepared-display decryption; inspect SQL). Test real lock wait, terminal auth await, rollback and actual worker-exit gates for expiry/backward/non-UTC time and earliest consent/open expiry; tasks created inside try/finally, deterministic events, release/cancel/join all owned tasks. Test cleanup exception/cancellation returns no model. Do not assert immutability of the database after rollback.
- [ ] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_views.py tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_owner_consent_views.py -q`, Ruff check/format for the two new files, and `.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- [ ] Self-review then independent Spec/Quality gate. Freeze reader API before Task 3; no commit.


## Report and ownership

Read the formal design in full and the root-reviewed .superpowers/sdd/owner-overview-read-task-2-preflight.md for concrete source pointers. Only the two new Task2 paths may be edited after explicit root dispatch. Task1 helper interface is immutable-data transfer followed by overview_snapshot_from_data outside run_sync. Do not edit Task1 or shared fixtures. Report .superpowers/sdd/owner-overview-read-task-2-report.md with actual RED/GREEN, static results, final hashes and concerns; freeze for independent review. No Git writes. This prepared brief is NOT implementation authorization until root dispatch.
