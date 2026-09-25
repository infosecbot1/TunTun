# Owner Overview Read Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:subagent-driven-development (recommended) or superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [x]`) syntax for tracking.

**Goal:** Connect the existing Overview GET to truthful bounded household profile, consent-review and owner-console prepared-operation snapshots.

**Architecture:** A metadata-only synchronous selector returns detached bounded records inside one actual authorized SQLCipher UoW. A reader evaluates canonical consent states and checks authorization/time through rollback and exit, then the existing route performs its normal final authentication. Production composition supplies the existing exact auth/factory/clock/consent services.

**Tech Stack:** Existing Python 3.12, SQLCipher/SQLAlchemy, FastAPI/Pydantic and pytest. Existing TypeScript decoder parity repair is separately root-owned; no new dependency.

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
- Task 1 selector and Task 2 reader have disjoint file ownership and may be authored in parallel against the fixed transfer interface. Task 2's initial behavioral RED must use only its own minimal unimplemented callable seam, without importing/running Task 1 while that production file is being edited. Task 2 integration tests wait for root's explicit Task 1 production-freeze handshake; any later Task 1 edit requires stopping dependent tests first. Task 3 normally waits for both component gates; root may authorize disjoint Task 3 authoring after both production pieces are reviewed and frozen while test-only coverage findings are corrected. Task 3 must not import or collect any actively edited test file. Any dependent production change still requires all dependent handles terminal and a new freeze handshake. All component reviews and final-byte coverage must close before whole-increment acceptance. Every task still requires behavioral RED/GREEN, self-review and independent Spec/Quality review; parallel authoring is not acceptance.
- Root separately owns the two-file existing TS overview decoder parity change. Require its accepted evidence at integration; do not edit its files here.
- Coordinate `bootstrap/owner_read_views.py` and shared fixture ownership with any concurrent approval-reader increment. Never test actively edited shared files.
- Installed owner-app assembly remains separate unfinished work.

## Task 1: Bounded metadata snapshot

**Files:**

- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- Create `tests/integration/storage/test_owner_overview_snapshots.py`.

**Interfaces:** frozen slotted `OverviewSubject(subject_id: UUID, profile_class: ProfileClass, active: bool)` and `OverviewSnapshot(subjects: tuple[OverviewSubject, ...], pending_operation_count: int, next_operation_change_at: datetime | None)` outside the worker. `OverviewSubjectData = tuple[UUID, str, bool]`; `OverviewSnapshotData = tuple[tuple[OverviewSubjectData, ...], int, datetime | None]`. `select_owner_overview(tx: UnitOfWorkProtocol, household_id: UUID, observed_at: datetime) -> OverviewSnapshotData`; `overview_snapshot_from_data(data: OverviewSnapshotData) -> OverviewSnapshot` reconstructs after `run_sync`. Validate exact tuple shapes, at most 16 subjects, exact UUID/bool, canonical non-Guest ProfileClass, pending 0..128 and optional exact UTC boundary. No worker allowlist changes.

- [x] Capture exact new-file absence/baseline with root. Read the design's complete scope/validation rules, existing `owner_metadata_snapshots.py`, `owner_auth_repositories.py:_expire_stale_prepared/_claim_matches_prepared`, migrations 0008/0015, and executor/finalization paths. Do not call expiry or lock/execute methods from selection.
- [x] Establish tests with actual `migrated_database`; reuse `test_owner_metadata_views.runtime` as fixture alias `metadata_runtime` and `_profile` for scoped subject rows. Use `test_prepared_expiry._insert_pair` as the exact preparation construction reference, but create a new local `_prepared_pair` taking this fixture's household/owner/session/clock so no fixed foreign fixture identity leaks into the test. For external cases use actual action proposal/prepared/claim insert repository paths with synthetic encryption; GET itself must not select those ciphertext fields.
- [x] Write behavioral RED after introducing only the callable seam: one real owner and one inactive subject must produce total 2, active 1, no pending operations. Test directly in a real factory UoW and roll back:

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

- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py -q`; record behavioral failure, not import failure alone.
- [x] Implement strict local canonical UUID/UTC/int parsers and immutable snapshots. Use these concrete primitives:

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

- [x] Select the seven subject metadata columns stated in the design with household predicate, deterministic id order and LIMIT 17. Validate every returned row before reducing, including active/revoked/time/class coherence; reject overflow instead of trimming. Return no raw rows, ciphertext or subject labels.
- [x] Implement candidate scope with LEFT JOINs rather than scope-erasing INNER JOINs. The WHERE/order/bound structure is:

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
- [x] Preserve external completion interval: for open require pending/no claim/no receipt; for external-pending validate claim binding/closed state/coherence and permit executed proposal with matching succeeded-claim receipt while prepared finalization remains pending. Never count claim success as prepared completion. Add a fixture that pauses between actual external completion and `_finalize_external` to prove this state is real.
- [x] Reuse `services.actions.claims.ActionExecutionClaim` for the scalar claim validation. Construct it from the selected canonical IDs, provider/state and parsed nullable timestamps/receipt; its existing `__post_init__` validates six-state coherence. Add cross-row equality and no-future-observation checks only. Do not duplicate its state-shape table or treat its construction as authenticated claim authority.
- [x] Cover real revocation/deletion closure: both revoked terminal claim states allow pending OR expired proposal with no receipt while prepared remains external_pending. Actual revocation handler/executor can leave proposal pending; actual profile-deletion inventory closure expires it. Use real claim disposal and at least one actual inventory-closure helper witness, not only hand-written state updates. Other non-succeeded states still require pending; succeeded requires exact executed/receipt linkage. Root's source-backed correction is in the formal design.
- [x] Add a deterministic writer-backed chronology test using actual `MutationCoordinator.prepare` and actual `ActionProposalService.stage_in_uow`, with the mutable injected clock advanced by one second immediately before real staging (the wrapper delegates without replacing its result). Query persisted prepared/proposal metadata and assert `prepared.created_at < proposal.created_at`; choose a mapped proposal lifetime beyond `_MAX_PREPARED_LIFETIME` and assert `prepared.expires_at < proposal.expires_at`. Advance observation past staging but before preparation expiry; selector must count one. Advance to preparation expiry; it must count zero. No sleep or frozen-clock-only proof. Validate each own created/expiry interval and `prepared.expires_at <= proposal.expires_at`, never cross-order the creation timestamps or require proposal creation before preparation expiry. Add canonical zero-UUID parser/metadata cases to prove this selector adds no blanket nonzero restriction; source foreign-key and existing auth constraints still apply normally.
- [x] Add exact source cases: 0/1/16/17 subjects; active/inactive and foreign household; malformed UUID/time/class/lifecycle; 0/128/129 counted operations; 129 elapsed-open with zero count; 4096/4097 inspection boundary; foreign linked rows excluded; missing proposal/session, cross-household disagreement, wrong origin/session/idempotency/subject, malformed state/expiry fail; current and old/revoked session operations included; open at exact expiry excluded; external pending past expiry and completed-claim interval counted; terminal preparations excluded. Corruption tests use isolated synthetic rows/constraint-disable fixtures only, restore settings in finally and never weaken production schema.
- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_prepared_expiry.py -q`, then `.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py tests/integration/storage/test_owner_overview_snapshots.py` and matching `ruff format --check` paths. Run `.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- [x] Self-review then submit the exact two-file before-relative packet for independent Spec/Quality review. Freeze the snapshot interface before Task 2.

## Task 2: Canonical consent and actual-authority reader

**Files:**

- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py`.
- Create `tests/integration/storage/test_owner_overview_views.py`.

**Interfaces:** `SqlOwnerOverviewReader` constructor keywords household_id/async_uow_factory/clock/authority/consents exactly as the design; method `overview(context: OwnerRequestContext) -> OverviewView`. Consumes Task 1 `OverviewSnapshotData` from `run_sync`, reconstructs exact records via `overview_snapshot_from_data`, and uses canonical `ConsentLatestAssessment`, `applicable_consent_purposes`, `ConsentService.assess_latest_in_uow`.

- [x] Reuse actual `test_owner_metadata_views.runtime` and `test_owner_consent_views._service/_receipt` fixtures, not always-success authority spies. Define a local `_reader(rt)` constructing the new class from `rt.household`, `rt.factory`, `rt.clock`, `rt.service`, and `_service(rt)`. No production-container dependency is needed for this household SQL reader.
- [x] Write RED demonstrating legitimate optional missing/revoked consent is healthy while an expired signed grant needs review:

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
- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_views.py -q` and record the behavior failure. Implement exact context/principal/session-window/household/type checks and service.require_uow_factory. Canonical assessment reduction is:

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
- [x] Implement exact sequence: auth time after lock → real require_current_in_uow → observed time → selector → all consent assessments → same-UoW terminal auth → time/session/boundary checks → rollback → full exit → synchronous final time/context/boundary/strict model reconstruction. Build `OverviewView(generated_at=observed_at, profile_count=len(snapshot.subjects), active_profile_count=sum(row.active for row in snapshot.subjects), consent_health=health, pending_operation_count=snapshot.pending_operation_count)`. Every auth result must be exact unchanged OwnerRequestContext. All time samples nondecreasing; publication must precede minimum consent/preparation boundary and session expiry. Cancellation propagates; route maps source errors unavailable. Do not add new global sole-owner semantics.
- [x] Test all six signed consent states, adult7/child8 applicability, inactive subjects excluded from assessments but included in total, corrupt receipt despite another attention row, foreign scope, zero-active inconsistency, exact session/credential/generation/profile revocation, mismatched factory/context, and no SQL writes/decryption (trap commit, ProfileCrypto label/traits, prepared-display decryption; inspect SQL). Test real lock wait, terminal auth await, rollback and actual worker-exit gates for expiry/backward/non-UTC time and earliest consent/open expiry; tasks created inside try/finally, deterministic events, release/cancel/join all owned tasks. Test cleanup exception/cancellation returns no model. Do not assert immutability of the database after rollback.
- [x] Run `.venv/bin/pytest tests/integration/storage/test_owner_overview_views.py tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_owner_consent_views.py -q`, Ruff check/format for the two new files, and `.venv/bin/mypy --strict apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- [x] Self-review then independent Spec/Quality gate. Freeze reader API before Task 3; no commit.

## Task 3: Real builder and connected Overview HTTP

**Files:**

- Modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`.
- Modify `tests/unit/api/test_owner_read_composition.py`.
- Modify `tests/integration/storage/test_owner_read_runtime.py`.
- Create `tests/integration/test_owner_overview_http.py`.

**Interfaces:** builder signatures and OverviewReader port remain unchanged; existing route/auth helper unchanged. Only the overview slot changes from unavailable to the new reader.

- [x] Acquire builder/shared-fixture ownership from root, capture exact beforecopies. New signed HTTP fixture reuses stable actual passkey helpers in `test_production_owner_passkeys.py` and production `_build_container` from `tests/integration/privacy/test_runtime_observation_composition.py`; use the accepted Privacy HTTP fixture recipe as a reference, not an import dependency on its private runtime. Factory, production clock, auth and source bundles must be exact. Keep real ProductionContainer source construction for required Privacy/offline/Reachy bundles, real passkey login + DPoP, private SQLCipher and lease/factory cleanup. Do not invoke lifecycle/native/provider operations.
- [x] Write RED signed GET `/api/v1/overview` expecting exact five-field response with real owner count, neutral missing-consent health and zero prepared operations; observe existing unavailable 503.
- [x] Compose the concrete reader:

```python
overview_reader = SqlOwnerOverviewReader(
    household_id=household_id,
    async_uow_factory=async_uow_factory,
    clock=clock,
    authority=service,
    consents=consents,
)
```

  Add the exact import and set `overview_reader=overview_reader.overview` in OwnerReadPorts. Do not change other slots or mutation auth. Unit composition spy captures all five identities and asserts exact reuse. Remove only overview from unavailable inventories: currently lines 526+ in unit composition and 530+ in storage runtime. The storage runtime deliberately retains an invalid FACE consent receipt at its lines257–270, with explicit corrupt-consent503 coverage at695–698. Preserve that fixture and expect real Overview503 there, asserting the port is bound to the concrete reader with exact dependencies rather than the old unavailable placeholder. Do not append replacement receipts to make this intentionally corrupt fixture healthy. The new clean signed HTTP fixture must separately prove actual200/counts. Preserve all other existing assertions.
- [x] Add connected cases: unauthenticated401; signed real healthy result; revoked/expired consent matrix; total-vs-active without labels; pending open/external interval via real durable workflow; cross-household exclusion; malformed/overflow source503 with no details; ordinary terminal auth revocation401; source failure no partial result. Existing route serialization returns exactly the unchanged DTO. Prove request nonce writes still work while reader UoWs roll back. No route fake or dict-success substitute.
- [x] Run `.venv/bin/pytest tests/integration/test_owner_overview_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q`; then scoped Ruff/check-format over the four Task 3 files and `.venv/bin/mypy --strict apps/core/src/tuntun_core/bootstrap/owner_read_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_views.py apps/core/src/tuntun_core/adapters/sqlcipher/owner_overview_snapshots.py`.
- [x] Self-review and independent Spec/Quality gate. Report source/offline completion only after whole-increment review; installed assembly remains separate.

## Root integration and acceptance

- [x] Fully review and promote these decisions, including the 4096-row internal ceiling and exact external-pending transitional semantics. Reconcile selected field semantics with the separately owned decoder parity plan; do not modify its source.
- [x] Run the complete increment gate: `.venv/bin/pytest tests/integration/storage/test_owner_overview_snapshots.py tests/integration/storage/test_owner_overview_views.py tests/integration/test_owner_overview_http.py tests/integration/storage/test_owner_consent_views.py tests/integration/storage/test_prepared_expiry.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q`.
- [x] Run scoped Ruff/check-format and strict typing commands above on final frozen bytes. Retain warnings; no suppression. Root separately verifies whitespace/preservation according to its existing authority.
- [x] Incorporate root's separately accepted overview decoder enum/bounds/timestamp/zero/active≤total parity evidence. Run its affected client tests and TypeScript gate only if integration edits changed those bytes or exposed a concrete gap; no arbitrary broad rerun.
- [x] Independent whole-increment review checks adopted non-coercive health semantics, metadata-only scope/dangling joins, all prepared states and transitional completion, exact auth/clock/cleanup, existing route boundary limits and fixture preservation. Correct findings and rerun affected gates.
- [x] Record final manifests/results and close checkboxes only from evidence. Count Overview accepted only after all gates; leave installed server/application, approvals, audit/search and remaining Phase 1 work open.

## Source-backed worker correction

Task 1 reproduced the shared worker rejecting the domain ProfileClass enum.
The root read `repository_facade._inspect_data_value` and the existing metadata
selector/reader transfer pattern and adopted primitive tuple transfer plus exact
outside-worker reconstruction. The original behavioral RED remains distinct from
this integration failure. Task 1 must prove real `run_sync` success, including the
16-subject boundary; Task 2 consumes the corrected interface. No shared safety
boundary or public schema is changed.

## Self-review

The plan allocates source selection, actual-authority/consent reader and connected composition separately, with explicit ownership and review gates. Public contracts and zero acceptance remain unchanged. No SQL maintenance, new consent policy or raw memory disclosure is selected. The source inspection found external execution can precede prepared finalization, so Task 1 explicitly covers that real interval. Root completed formal promotion after correcting canonical-zero UUID and real increasing-clock creation ordering. Source implementation is authorized only by individual task dispatches.

## Root acceptance — 2026-09-21

All three components and whole-increment review are Spec Compliant / Quality Approved;
Task1 I1/I2/I3 and Task2 M1 closed. Root final eleven-module gate83894→ef2a3a
passed366tests, one inherited LangGraph warning,396.71s; eight-file Ruff/format
and three-source strict mypy passed. Exact client decoder bytes retain accepted
478admin/TypeScript/lint/build evidence; no frontend integration edits.
Final preservation:478/482baseline paths unchanged, three assigned Task3 overlaps
plus root-only client-mini-plan closure, zero missing/unexpected. Ten validation
hashes match; HEAD unchanged/index empty. See owner-overview-read-root-final.md.
Overview is ACCEPTED SOURCE/OFFLINE, uncommitted/undeployed; owner reads15/19.
Installed serving, approval/search/audit, physical/home and fullPhase1 remain open.
