# Owner approval reader — Task 6 implementation brief

2026-09-22. **Design only. This brief grants no source, test, import, SQL, fixture,
collection, or execution authority.** Implementation starts only after root freezes
Tasks 1–5, reconciles the mutable child-memory source lane, and releases an exact
path manifest.

## Goal and fixed public boundary

ROOT DESIGN ACCEPTANCE 2026-09-22: root read the full brief f80439, controlling
design8194bf, adjudication67b204 and Task6/7 text8975a9. Actual signatures, one
verification material, two-stage support return, real sole-owner admission,
metadata helper and P256/DPoP fixture were checked06bca3/81a751/7e27bf/fb3f5a.
The four named direct HTTP caller paths are approved as mechanical scope additions;
the future full audit manifest is exactly TWELVE paths (three new, nine existing).
The preflight disposition below keeps the fake-port app-composition test unchanged,
so eleven paths are writable and the twelfth remains a read/run preservation gate.
This is design acceptance only, not source/test/import/SQL release. Fresh beforecopies
and final child/direct/closure dependency handoff remain prerequisites.

Two implementation precision requirements:

- The publication deadline is the earliest pending request deadline from the FULL
  projected canonical set BEFORE cursor/filter/limit, plus the relevant current
  consent boundaries. An excluded/off-page pending row can become eligible under an
  expired filter during cleanup. Add a gated-exit case for that crossing, including
  an initially empty filtered page. Do not calculate freshness only from returned
  rows or mint a success after a request state used by selection changed with time.
- Distinguish well-formed inactive/missing-current-authority history from malformed
  current metadata before choosing a guardian hint. Do not catch arbitrary
  PermissionError from active-profile/consent helpers and downgrade corruption to an
  ordinary summary. Inspect/normalize the bounded body-free current rows and
  expressly handle legitimate non-current states; retained history remains visible.
  No private proposal body or whole-draft MAC verification is added to GET.

The whole-draft MAC limitation is correctly explicit and does not enlarge mutation
authority. Constructor keys remain mandatory and tied by object identity to the
actual installed bundle. Existing exact auth/source guards remain. These are small
internal integration choices under delegated authority; no product approval asked.

Replace only the approval-list unavailable port with the real rollback-only owner
reader. Keep the existing route and port exactly:

```python
OwnerReadPorts.approvals(
    context: OwnerRequestContext,
    filters: ApprovalFilter,
) -> ApprovalListView
```

The reader consumes the already accepted request/event evidence, two-stage scalar
snapshot, historical verifier, pure projection, and token cipher. It does not
duplicate or modify those prerequisites, decrypt a private proposal body, create a
new route/envelope, issue a mutation authorization, add a listener/provider, or
claim installed operation.

## Exact implementation paths

Primary Task 6 paths from the controlling plan:

- Create `apps/core/src/tuntun_core/adapters/sqlcipher/owner_approval_views.py`.
- Create `tests/integration/storage/test_owner_approval_views.py`.
- Create `tests/integration/test_owner_approval_http.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/owner_read_views.py`.
- Modify `apps/core/src/tuntun_core/bootstrap/owner_mutations.py`.
- Modify `tests/unit/api/test_owner_read_composition.py`.
- Modify `tests/integration/storage/test_owner_read_runtime.py`.
- Preserve `tests/integration/api/test_owner_app_composition.py` byte-for-byte and
  run it as a compatibility gate. Its fake `_Reads.approvals` route-contract
  coverage does not construct the production reader. The concrete binding belongs
  in `test_owner_read_runtime.py` and the new signed HTTP module, not a duplicated
  production fixture in this file.

The following concrete caller fallout is included in the accepted path manifest.
Making `approval_history_keys` mandatory breaks four existing direct callers of
`build_owner_read_ports` which are not named in the Task 6 modify list:

- `tests/integration/test_owner_overview_http.py:141`
- `tests/integration/test_owner_offline_http.py:184`
- `tests/integration/test_owner_privacy_http.py:128`
- `tests/integration/test_owner_reachy_access_http.py:77`

Each needs the same mechanical keyword
`approval_history_keys=ApprovalHistoryVerificationKeys(keys.action_parameters)`.
Do not hide this fallout with a default, optional key, inferred alternate key, or
successful verifier callback. Root has included these four test paths in the
implementation manifest. This is an implementation-scope issue, not a product-policy
ambiguity.

ROOT PREFLIGHT DISPOSITION 2026-09-22: source preflight390fdfe9 and root reads
36d6b4/5d4590/101662/e577c4 establish that app-composition has no legacy/corrupt
production approval fixture. The earlier instruction to preserve such a fixture
and assert concrete binding there was mistaken. Keep that file unchanged. The real
runtime fixture has a deliberately corrupt FACE consent/enrollment source, but no
staged approval request; preserve its existing consent/Overview 503 assertions.
Assert the concrete approval binding, separate same-key locator cipher, and a
healthy empty approval read in that runtime fixture. Do not globally assess
unrelated consent rows or fabricate approval evidence to alter either outcome.
New signed HTTP tests already own real approval corruption/legacy 503 coverage.
This corrects test placement only, not any route, validation, or product policy.

## Accepted interfaces to consume unchanged

Use these current interfaces directly:

```python
load_approval_evidence_data(
    tx: UnitOfWorkProtocol,
    household_id: UUID,
    observed_at: datetime,
) -> ApprovalHistoryData

approval_history_snapshot_from_data(
    data: ApprovalHistoryData,
) -> ApprovalHistorySnapshot

approval_history_support_selection(
    snapshot: ApprovalHistorySnapshot,
    *,
    keys: ApprovalHistoryVerificationKeys,
) -> ApprovalSupportSelectionData

load_approval_support_data(
    tx: UnitOfWorkProtocol,
    selection: ApprovalSupportSelectionData,
) -> tuple[tuple[str, HistoryFields], ...]

verify_approval_history(
    snapshot: ApprovalHistorySnapshot,
    *,
    keys: ApprovalHistoryVerificationKeys,
) -> VerifiedApprovalHistory

project_approval_requests(
    history: VerifiedApprovalHistory,
    *,
    now: datetime,
) -> tuple[ProjectedApprovalRequest, ...]
```

Use `OwnerApprovalTokenCipher.seal_request/open_request` with
`ApprovalHandleTarget`, and `seal_cursor/open_cursor` with
`ApprovalCursorTarget`. The accepted codec already binds the exact loopback
principal/session/generations, household, key ID and filter/order; request handles
are 114 characters with prefix `appr_r1_`, cursors use `aprc_r1_`. Do not add a
clock to the codec.

The exact reader constructor is:

```python
SqlOwnerApprovalReader(
    *,
    household_id: UUID,
    async_uow_factory: AsyncUnitOfWorkFactory,
    clock: ClockPort,
    keys: Task1IdentityKeyBundle,
    authority: ProductionOwnerPasskeyAuthService,
    consents: ConsentService,
    history_keys: ApprovalHistoryVerificationKeys,
)
```

It exposes only:

```python
async def approvals(
    self,
    context: OwnerRequestContext,
    filters: ApprovalFilter,
) -> ApprovalListView: ...
```

At construction, require exact concrete dependency types, call
`authority.require_uow_factory(async_uow_factory)`, require
`history_keys.request_decision_material is keys.action_parameters`, and construct
the reader's one `OwnerApprovalTokenCipher` from
`keys.action_parameters.root_key`, `keys.action_parameters.key_id`, and the exact
household. Equality of copied key bytes is insufficient: the verification material
must be the installed bundle object.

## Reader transaction and publication algorithm

Implement one fail-closed operation with one rollback-only UoW:

1. Strictly reconstruct an exact `OwnerRequestContext`/`AdminSessionPrincipal` and
   exact `ApprovalFilter` from copied scalar fields before the first await. Require
   loopback access and `lan_origin_generation is None`, because the accepted token
   AAD does not claim LAN issuance. Capture immutable scalar fingerprints of both
   originals; later equality checks must detect in-place mutation as well as object
   replacement.
2. Enter `async_uow_factory()` and sample the first UTC clock value only after lock
   acquisition. Reject backward/non-UTC time or a time outside the original idle and
   absolute session window. Call the actual
   `ProductionOwnerPasskeyAuthService.require_sole_current_owner_in_uow` and require
   the returned exact context to equal the original.
3. If a cursor exists, authenticate it now with the original context, complete
   filter and current time. Retain its exact `(created_at, namespace, UUID.bytes,
   version)` boundary. A bad namespace, session, filter, order, key, expiry or token
   fails the whole read.
4. Set one `observed_at` and call `load_approval_evidence_data` through this UoW's
   `run_sync`. Reconstruct the stage-1 snapshot and call
   `approval_history_support_selection(snapshot, keys=history_keys)` outside the SQL
   worker. This authenticates all candidate request/event envelopes before support
   IDs can drive selection.
5. Call `load_approval_support_data` through the same UoW. Combine its primitive
   rows with the original stage-1 rows under the unchanged household and
   `observed_at`, reconstruct a new snapshot, and call
   `verify_approval_history(..., keys=history_keys)`. Then call
   `project_approval_requests(..., now=observed_at)`. Do not catch corruption as an
   empty or partial page. The accepted 4096 candidate and 4096 cumulative-support
   limits remain whole-page failure gates.
6. For projected rows, collect only body-free current presentation facts needed for
   consent health and the optional guardian hint. Record them in exact immutable
   internal tuples/dataclasses. Re-run these current checks before rollback and
   require exact equality. Call the same real owner admission again in the same UoW;
   recheck original context/filter fingerprints, household, session and generations.
7. Compute the earliest future publication boundary from every projected pending
   request deadline before cursor/filter/limit and every applicable current consent
   assessment `next_change_at`. Rejected/approved/expired/closed request deadlines
   are historical and are not page freshness boundaries. The original idle and
   absolute session limits remain separate mandatory bounds.
8. Explicitly `await uow.rollback()`. Let the actual `AsyncUnitOfWork.__aexit__`
   finish and release SQL ownership. No response model, handle or cursor may escape
   before actual exit completes.
9. Immediately after exit, synchronously recheck exact context/filter fingerprints,
   monotonic clock progression, session bounds and the earliest publication
   boundary. A pending deadline or consent boundary reached at equality is
   unavailable. Perform no await before the final exact public reconstruction.
10. At the actual issuance clock sample, precompute handle expiry as
    `min(now + 5 minutes, idle_expires_at, absolute_expires_at)` and additionally
    include `request.expires_at` only for a pending handle. Historical handles and
    cursors deliberately omit the historical request deadline. Seal all handles and
    any next cursor with those precomputed expiries, strictly reconstruct each
    `ApprovalSummaryView`, then the exact `ApprovalListView`, and make one final
    synchronous time/context/filter/boundary check before returning.

There must be no `commit`, locator insert/delete, evidence insert/update, source
status update, audit write, or hidden second UoW. Route-level ordinary final request
authentication remains in `require_exact_owner_filtered_read_model`; the reader's
post-exit check is an additional snapshot-publication fence, not a substitute.

## Body-free current child eligibility hint

`approval.memory.guardian_review` is presentation metadata only. It may replace the
pure projection summary only for an underlying memory request which is currently
pending and passes all available body-free preflight:

- signed request namespace/key/version/household/target and request deadline match
  current `_proposal_admission_metadata` exactly;
- current source status is `pending`, the deadline is still future, operation is
  create/replace rather than delete, and the metadata kind is not working memory;
- `_load_exact_scoped_profile` returns the exact active K2/N1 target;
- `_load_current_active_guardian` returns the exact active adult owner from the
  request context;
- real `ConsentService.assess_latest_in_uow` for
  `ConsentPurpose.CHILD_DURABLE_MEMORY` is `granted`, and its exact current signed
  receipt is present;
- `_child_proposal_authority` parses as the exact captured row and its household,
  subject, proposal/version, allowed operation/audience, subject authority
  generation, guardian identity/generation and consent receipt ID agree with the
  signed request and those current facts.

Use the corresponding helper behavior from the preserved direct-before
`local_memory.py`/`memory_approval_locators.py` as the design reference. Those live
files are currently mutable in the child-memory lane: implementation must first
receive their final frozen hashes, compare the preserved before image, and re-read
the exact live signatures. Task 6 must not edit them.

Crucially, this preflight does **not** authenticate the captured proposal's whole
draft MAC. `MemoryChildAuthorityCommitments.require_proposal` needs the private
draft/context and cannot be invoked body-free. Do not load `_proposal_row`, call the
locator's private `_load_current`, decrypt content, invent an authority-only MAC, or
describe the eligibility hint as full proposal-integrity proof. The signed approval
request certificate plus exact current/captured metadata justify only finite UI
eligibility. `SqlMemoryApprovalLocatorService.resolve_in_uow` remains mandatory and
performs full current authority, private draft, commitment, audience, operation and
replacement-body integrity checks before any mutation. A stale displayed handle
must therefore fail after consent, guardian, authority generation, proposal version
or status changes.

Structurally malformed or contradictory mandatory current rows fail the whole page.
A well-formed but no-longer-current/unsupported historical row keeps its ordinary
finite read-only summary and receives no guardian hint.

## Exact public mapping, filtering and pagination

ROOT SOURCE-BACKED TEST PRECISION 2026-09-22: current called action producers
emit direct_target_count only 1/None (proposals.py:550); called memory producers
emit 1 (local_memory.py:349). Both currently emit storage_impact=unavailable.
Do not fabricate signed producer evidence or add product behavior to exercise
unsupported positive cohorts. Real producer-to-reader integration must preserve
those actual signed facts and prove single/unavailable counts, actual sensitivity,
risk and assurance, and unavailable storage impact. Separately, in the already
owned test_owner_approval_views.py, add mapping-only parameterized tests for the
real private `_count_impact(count)` helper that the future reader itself calls.
Cover None, 0, 1, every 2..9, 10 and a larger accepted integer. This helper returns
the existing ApprovalCountImpact values below; it adds no route or authority.
Author this deferred-import test now; implement the helper only in the released
reader source after callable behavioral RED. No third test module or production
path is needed. A mapping-only result must not be reported as a producer cohort.
Constructed already-verified fixtures are not new signed production evidence.
Current request-evidence grammar requires version exactly 1
(ApprovalRequestKey.__post_init__), not merely the called producer convention.
Equal-time ordering tests must cover actual namespace/UUID ordering and decoded
version=1. Retain a negative stale/version-mismatch case; do not fabricate a
successful version-2 history cohort. The token codec also revalidates this same
request-key grammar; malformed-version rejection is not multi-version staging.
Do not disable foreign keys or CHECK constraints for that test. Prove the forbidden
source-version update is rejected with the original relational state unchanged,
alongside invalid-version key/token rejection; do not claim successful version2
staging or that an unchanged valid version1 handle should lose its authority.

- Preserve signed `risk`, `sensitivity` and `storage_impact`; never look up today's
  registry or turn unavailable into low/none.
- Map signed `direct_target_count`: `None -> unavailable`, `0 -> none`, `1 ->
  single`, `2..9 -> few`, `>=10 -> many`. This is direct logical target count only.
- `consent_health` is `ok` only for a current exact granted applicable child-memory
  consent; current missing/revoked/expired/not-yet-valid/authority-changed consent is
  `needs_attention`; requests with no established applicable current consent or an
  inactive historical subject are `unavailable`. Consent state never relabels the
  immutable request decision.
- Set `requires_step_up=True` for the exact guardian hint. For other rows, set it
  only when the row is pending, action-backed, and its signed
  `required_assurance` is one of `confirmed`, `pin_verified`, `passkey_verified`, or
  `recovery_verified`. Approved/rejected/expired/closed history and underlying
  memory rows without the hint return false. Risk never supplies this value.
- Handle target is the signed child/subject target for memory namespace and the
  signed `resource_id` (including genuine `None`) for action namespace.
  `pending_at_issuance` is true only for the projected pending state.
- Apply the authenticated cursor boundary after full verification/projection and
  memory-action folding. Then filter by exact projected state/kind/risk. An explicit
  `risk=unavailable` selects it; known-risk filters exclude it; no risk filter keeps
  it. Select `limit + 1`, return at most `limit`, and seal a next cursor at the last
  returned canonical row only when another eligible row exists.
- Ordering remains the pure projection's ascending `(created_at, namespace,
  request UUID.bytes, version)`. Validate the entire bounded source before
  filtering, so corruption beyond the requested page still returns unavailable.

These are bounded internal choices already permitted by the controlling design;
they add no product-facing field or policy.

## Composition and exact caller fallout

Change `build_owner_read_ports` to require this keyword-only argument:

```python
approval_history_keys: ApprovalHistoryVerificationKeys
```

Before constructing any reader, require its exact type and
`approval_history_keys.request_decision_material is keys.action_parameters`.
Construct one `SqlOwnerApprovalReader` with the same household, factory, clock,
installed key bundle, exact `ProductionOwnerPasskeyAuthService`, real
`ConsentService`, and history keys. Bind only
`approval_list_reader=approval_reader.approvals`; owner search, search status and
audit remain unavailable. Keep all existing Privacy/Reachy/offline source-identity
guards byte-for-byte in behavior.

In `build_owner_profile_mutation_runtime`, construct:

```python
approval_history_keys = ApprovalHistoryVerificationKeys(keys.action_parameters)
```

and pass it to `build_owner_read_ports`. Keep the existing locator codec constructed
directly from `keys.action_parameters.root_key/key_id`; do not inspect private
fields of `PrivateCommitmentService`, share mutable cipher state, or weaken the
locator resolver.

Composition tests must assert the reader received the identical household,
factory, clock, key bundle, authority, consent service and exact history material;
copied/foreign history material fails before source construction. The runtime test
must assert the approval and memory locator ciphers derive from the installed key
slot while remaining separate objects.

## TDD order and genuine first RED

1. In new `tests/integration/test_owner_approval_http.py`, build the real migrated
   private SQLCipher runtime and actual `ProductionContainer`, construct the real
   auth/read composition, perform passkey login with a real P-256 assertion, and
   issue a correctly nonce-bound DPoP `GET /api/v1/approvals`. Copy the small signed
   request helper locally from the accepted neighboring HTTP pattern; do not import
   a private fixture from a test being edited in this task.
2. The first assertion is `200`, `Cache-Control: no-store`, and
   `{"items": [], "next_cursor": null}` for a healthy empty source. Before wiring,
   the real builder's `approval_list_reader=unavailable` makes this exact request
   return `503 owner_read_unavailable`. That is the connected behavior RED; an
   import error, missing migration, fake port or directly constructed reader is not.
3. Add the constructor/composition REDs, then implement the minimal empty-source
   reader and wiring to green the connected case.
4. Expand reader tests through actual called staging/evidence/event writers and the
   existing source accessors. Do not insert forged success envelopes to stand in for
   producer integration.
5. Complete the matrix below before broad gates. Freeze Tasks 1–5 and the final
   child-memory helper interfaces before collecting or running these imports.

## Required verification matrix

`tests/integration/storage/test_owner_approval_views.py` must prove:

- all five kinds, pending/approved/rejected/expired/closed, nullable supported
  historical review, original consumed grant rather than issued/retry/revocation
  time, and immutable decisions surviving later closure;
- exact memory action folding, independent memory delete/export, enrollment create
  distinct from cancellation, inactive historical owner-visible subject, and no
  private body/decrypt call;
- body-free guardian hint positive case, ordinary summary for unsupported/stale
  current facts, corrupt mandatory metadata unavailable, and actual resolver denial
  of a previously issued hint after consent/guardian/generation/version/status
  change;
- count mapping, unavailable bands/consent, recorded elevated assurance, finite
  summaries, explicit/unfiltered unavailable risk, limit 1/100, equal-time
  namespace/UUID/version cursor boundaries, no duplicates, and cursor/session/filter
  substitution denial;
- stage-1 authentication before support selection, stage-2/full verification,
  dangling/tampered rows, malformed data beyond the page, candidate/support
  overflow at 4097, and whole-page failure rather than omission;
- exact event order: initial auth, stage-1 worker, pure selection, stage-2 worker,
  full verification/projection, repeated current assessment, second auth, rollback,
  actual worker exit, synchronous final publication;
- clock backward/non-UTC movement, idle/absolute expiry, pending deadline equality,
  consent deadline equality, in-place context/filter mutation, worker/rollback/exit
  failures and cancellation never yield a model;
- a contender queued on the actual factory transaction lock cannot acquire before
  rollback and real `__aexit__`, but can acquire before public return once cleanup
  releases ownership;
- SQL traces distinguish route nonce/auth commits from the approval reader's
  rollback and show no locator/evidence/source/audit write from GET.

Async gate tests must create holder/reader/contender tasks only inside a protecting
`try/finally`, initialize every task handle to `None`, release every threading/event
gate in `finally`, cancel and gather every remaining task, and always delegate the
patched class-level `AsyncUnitOfWork.__aexit__`/real worker exit. If the injected
gate fails, preserve that primary exception and attach cleanup failure notes rather
than replacing it. A timeout does not authorize abandoning a UoW or factory lock.

`tests/integration/test_owner_approval_http.py` must additionally prove real signed
HTTP coverage for all five kinds, actual staging/event writers, original versus
retry/revocation evidence, folded memory and both legacy/new resolver handles,
independent enrollment cancellation, inactive history, filters/cursors,
corrupt/dangling/overflow 503, no-store, unsigned 401, and ordinary final request
revalidation 401. Release the `CoreProcessLease` and close the factory in a robust
fixture `finally`, attaching cleanup errors to a primary failure.

Existing test changes must:

- remove only approval from unavailable inventories in
  `test_owner_read_composition.py` and `test_owner_read_runtime.py`;
- retain owner search, search status and audit as unavailable;
- preserve `test_owner_app_composition.py` unchanged as a fake-port contract gate;
  assert concrete binding and healthy empty approval behavior in the actual
  `test_owner_read_runtime.py` fixture, preserving its unrelated corrupt FACE
  consent/Overview 503 cases; real approval corruption/legacy cases remain in the
  new signed HTTP/storage tests, never mint evidence merely to obtain 200;
- retain every accepted neighboring read assertion and cleanup path.

## Gates after implementation release

Focused RED/GREEN should use named nodes first. The final Task 6 gate is exactly:

```sh
.venv/bin/pytest tests/integration/storage/test_owner_approval_views.py tests/integration/test_owner_approval_http.py tests/unit/api/test_owner_read_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/api/test_owner_app_composition.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_reachy_access_http.py -q --tb=short
```

Then run scoped Ruff check/format on the exact final Python manifest and strict mypy
on the three production modules. Root separately performs preservation hashes,
whole-increment gates, and independent review tracing producer -> retained evidence
-> verifier -> projection -> reader -> builder -> signed HTTP -> actual memory
resolver. No command in this section was run while preparing this design-only brief.

## Ambiguity disposition

No unresolved product-policy decision was found. The four-path mandatory-constructor
caller fallout and app-composition preflight discrepancy are resolved above; full
implementation still requires the root's explicit frozen-dependency release. The child
proposal MAC boundary is not resolved by weakening proof: Task 6 emits only a
body-free, non-authorizing eligibility hint from signed request evidence and exact
current/captured metadata; the real resolver remains the sole full body-integrity
and mutation-admission boundary. If review instead requires the hint itself to
authenticate the existing whole-draft proposal MAC without reading the draft, that
is impossible with the current `MemoryChildAuthorityCommitments.require_proposal`
interface and must return for explicit design/source authority rather than inventing
body access or a second unsigned authority.
