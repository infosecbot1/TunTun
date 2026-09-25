# Profile Search Cleanup Cascade — Decision-Gated Repair Proposal

**2026-09-24 user decision:** The latest explicit "approved" adopts the direction
of verified-profile binding, target-specific search quiesce before deletion, and
blocked/pending retry when cleanup is uncertain. Older "not adopted" statements
below record the proposal's original state. Exact producer/restart linkage,
interfaces and executable tests still require source-grounded technical design;
the prose workstreams below are not execution instructions.

> **Status:** This is **not an executable implementation plan**. Do not dispatch it
> with `superpowers:executing-plans` or `superpowers:subagent-driven-development`.
> The authority, authentic subject-binding producer, persisted pre-route restart
> linkage, exact interfaces, tests, and runtime preflight remain unresolved. Design gate 0
> is a design/approval gate; Workstreams 1-6 are a bounded coverage proposal only.
> This source-only artifact grants no runtime, source-edit, Git, install,
> credential, or external authority.

**Goal:** Make real profile deletion remove the exact target's SearchStatus
projection in the same transaction as its route/receipt/consume evidence, preserve
watermark/accounting/audit history, and let the subject-revocation cascade prove
that stronger cleanup instead of invoking the ordinary complete-coverage search
invalidator a second time.

**Architecture:** Keep profile-specific cleanup before the generic subject
revocation cascade. An explicitly approved lifecycle owner must first fence any
live target-bound producer issuance and resolve an already-claimed mutation; only
then may the profile-deletion UoW capture and delete the exact target source,
index, and current projection. That UoW mints a content-opaque completion bound to
its issuer, subject, and transaction; the provider-route cascade consumes it to
revoke the cloud families without repeating ordinary web-search invalidation.

**Tech Stack:** Python 3.12, asyncio, SQLAlchemy/SQLCipher, existing
`AsyncUnitOfWork` transaction outcomes, `_OperationHandoff`, `_SearchStatusBridge`,
`SqlSearchStatusRepository`, profile-deletion and subject-revocation services,
pytest, Ruff, and strict mypy; no new dependency or migration unless the adopted
authority contract demonstrates that one is unavoidable.

## Global Constraints

- Preserve the accepted ordering in
  `.superpowers/sdd/search-settled-cleanup-production-blueprint.md:263-280`:
  authentic provider-call finalization and profile-owned search destruction occur
  before `SubjectAuthorityRevocationCascade.apply_in_uow`.
- Preserve the accepted profile-dependent removal effects in
  `.superpowers/sdd/search-status-task3-repository-blueprint.md:977-1015`:
  exact current projection or retained index only, exact captured key/revision,
  exact target route/receipt/consume removal, no replacement operation, and no
  reset of the household sequence watermark.
- Preserve `provider_calls`, `budget_reservations`, `cost_ledger`,
  `audit_receipts`, and `audit_segments` byte-for-byte for a settled target. Do not
  relabel plain rows as authenticated audit evidence.
- Keep `_require_unowned_route_removal_preflight` and ordinary
  `release_and_delete_proven_unsent_search_routes_in_transaction` strict. Do not
  mark incomplete coverage complete, delete a fixture route, broaden a catch, or
  add a boolean `skip_search`/`already_cleaned` flag.
- Session-table revocation is not producer authority. `SqlProfileSessionRevocations`
  only clears `sessions.speaker_subject_id`; `BEGIN IMMEDIATE`, a subject ID, or
  possession of `SqlProfileDataDestroyer` likewise proves neither issuance fencing
  nor a drained claimed mutation.
- `SearchActiveTaskRegistry` cancels only a live first-pass adapter task after
  commit. It is not the workflow/status owner and cannot authorize same-UoW
  SearchStatus deletion.
- Gate B is not silently pulled into this repair. Profile-dependent projection
  removal may use only an explicitly approved lifecycle-removal event; it may not
  manufacture `no_web`, `interrupted`, `failed`, an audit receipt, or cleanup
  completion.
- A completion value crossing into the cascade is opaque, identity-checked,
  one-shot, exact-subject-bound, and exact-active-transaction-bound. A dataclass
  copied from equal fields, a boolean, UUID, SQL absence, or rowcount is not proof.
- The existing generic `SubjectAuthorityRevocationCascade.apply_in_uow` behavior
  remains unchanged for every non-profile-deletion caller.
- Existing huge dirty-tree changes belong to the user. Before implementation,
  record beforeimages and hashes for every approved path; review only the exact
  task delta.
- All future commands use the bounded wrapper below with `TMPDIR=/private/tmp`,
  pytest cache disabled, and a 180-second process timeout. No installed/home DB,
  Keychain, native auth, settings, credential, network/provider, browser,
  listener, SSH, VPN, Reachy, device, package install, or Git write is authorized
  by this plan.

---

## Current source facts and the blocking contract

The immediate failure is deterministic and predates the continuity marker. The
profile destroyer calls `_destroy_profile_search_dependencies` before the subject
cascade (`data_lifecycle.py:2862-2884,2963-2968`). That helper deletes the target's
route/receipt/consume evidence and proves the profile route graph empty. The
cascade then reaches `ProviderRouteSubjectAuthorityRevocationHandler`, which still
calls `SqlSearchRouteAuthorizations.invalidate_subject_purpose_in_uow` and the
ordinary helper (`subject_revocation.py:348-386,487-529`;
`route_authorization.py:2006-2028`). The ordinary helper requires globally
complete SearchStatus coverage before selection (`route_authorization.py:1140-1163`),
so an honestly migrated incomplete database raises
`search_route_cleanup_integrity` even though the stronger target cleanup already
ran in the same UoW.

The compatibility fix is straightforward but incomplete: an opaque same-UoW
receipt can prevent the duplicate generic call. It is **not sufficient** because
`destroy_profile_search_evidence_in_transaction` currently ignores
`search_status_route_index`, `search_status_current`, and
`search_status_household`. On an installed complete-coverage database it would
leave the target projection behind or violate source/index/current consistency.

The repository already has rigorous ordinary owned-route machinery:

- `_OperationHandoff.close` and `_clean` fence its exact current admitted record,
  wait for a bound attempt, and own resource cleanup
  (`operation_handoff.py:611-839`).
- `_SearchStatusBridge` tracks one `_StatusSlot`, at most one issued/claimed
  `_Attempt`, transaction outcome, and exact committed candidate
  (`status_writes.py:131-186,1017-1703`).
- Its route-removal protocol captures the source under the exact original UoW,
  mints an owner-kind `"lifecycle"` mutation permit, and binds claim/candidate/
  acknowledgement to one transaction (`status_writes.py:1820-2301`).
- `SqlSearchStatusRepository.remove_route_source_in_uow` re-captures the exact
  current/index/source graph and performs an atomic ordinary unsent route removal
  (`search_status_repository.py:2271-2495`).

None of those interfaces authorizes profile deletion to take over the current
handoff. The handoff is invocation-local, requires its exact record/cleanup/task
owner, and exposes no subject-bound profile-removal method. The accepted
profile-dependent table row specifies required retention/deletion effects, but it
does not adopt the issuer, live-owner transfer, race behavior, or restart owner.
ROOT's progress ledger explicitly records that coupling as incomplete and dependent
on unadopted lifecycle authority (`.superpowers/sdd/progress.md:1577-1579`).

### Recommended minimum authority proposal (not adopted)

The least-collateral proposal is a new profile-deletion quiesce owner composed
with the **existing singleton** controlled-search handoff/bridge, not a second
bridge and not the after-commit first-pass canceller:

1. Extend actual authenticated search admission so the handoff captures an exact
   subject binding when `_OperationHandoff.begin` creates its record. Today
   `SessionAdmission` contains only household, turn, context session, and
   one-turn-context; therefore a pre-route operation cannot be proved to belong to
   (or be unrelated to) the profile being deleted. The binding must originate from
   the same authenticated profile/subject authority used by the workflow, not from
   a caller-supplied UUID.
2. Before `ProfileDeletionService` clears `sessions.speaker_subject_id`, ask the
   new quiesce owner for the exact target. It atomically blocks further issuance
   for that record, revokes an unclaimed permit, and waits for an already-claimed
   original UoW to reach committed or rolled-back plus complete native exit. It
   returns an opaque lease carrying the exact slot/key/revision and target subject;
   it does not choose a terminal outcome or fabricate an audit source.
3. Hold that lease across the real profile-destroy UoW. After provider
   finalization, the status repository re-captures the exact projection and removes
   it with the route/receipt/consume graph. Commit acknowledgement retires the
   slot; a delayed body callback remains invalid.
4. If the destroy UoW rolls back after quiescing, keep the exact slot fenced and
   the deletion job open/pending; do **not** resume old permits. A retry must reuse
   or supersede that exact quiesce lease through an explicitly adopted recovery
   owner. This intentionally makes the affected search unavailable until retry or
   approved recovery, rather than inventing `cancel`, `session_end`,
   `profile_deleted`, `interrupted`, or `failed` provenance.
5. A prior-process persisted projection has no valid live permit. The adopted
   deletion-recovery owner may remove it only after proving the process epoch is
   stale and capturing the exact subject binding required by the adopted design.

Items 1 and 5 are still design work, not interfaces: current source does not name
the authentic producer that may add the subject binding, and no persisted pre-route
record carries enough subject linkage for restart deletion. The proposal does not
authorize choosing either answer during implementation.

This is materially new authority, not merely implementation of the adopted SQL
retention row. It changes who can fence the workflow's private producer, how an
authenticated subject is bound before a route exists, and what happens to a live
operation when the later deletion transaction rolls back. None of those decisions
is present in the profile-search cleanup acceptance or the SearchStatus table.

The apparent alternative—pause/drain the whole household—also requires user
approval and is broader: it temporarily blocks unrelated profiles' searches. It
must preserve their durable current/index/source records byte-for-byte, and by
itself still does not answer whether a pre-route projection belongs to the deleted
profile. It is therefore not a complete substitute for exact subject binding.

**Minimum user decision:** approve or reject (a) adding authenticated subject
binding to admission/handoff for this lifecycle purpose, (b) the target-specific
quiesce lease as the only live producer-removal issuer, and (c) fail-closed
rollback semantics that leave the exact slot fenced and deletion job retryable
without a fabricated terminal outcome. If any item is rejected, ROOT needs a new
complete authority design before implementation.

## Required bounded command wrapper

Every future Python, pytest, Ruff, format, or mypy command in this plan is prefixed
with `bounded`:

```sh
bounded() {
  .venv/bin/python -c '
import os, signal, subprocess, sys
def interrupted(signum, frame):
    raise KeyboardInterrupt
signal.signal(signal.SIGTERM, interrupted)
child_env = dict(os.environ, TMPDIR="/private/tmp")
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

On timeout, reap the process group, retain the raw result, and stop. Do not run an
unbounded or broadened replacement.

## Candidate file responsibility map after design approval

| Path | Responsibility |
| --- | --- |
| `apps/core/src/tuntun_core/services/sessions/manager.py` and `apps/core/src/tuntun_core/services/search/workflow.py` | Carry the Design gate 0-approved authenticated subject binding into the exact admitted handoff, or preserve the approved boundary if ROOT selects another binding point. Current `SessionAdmission` itself has no subject. |
| `apps/core/src/tuntun_core/services/search/status_writes.py` | Extend the existing private one-slot issuance/claim state machine only if the adopted contract chooses `_SearchStatusBridge` as the lifecycle authority issuer. No repository SQL belongs here. |
| `apps/core/src/tuntun_core/services/search/operation_handoff.py` | Expose only the adopted exact-record close/drain handoff. It must not accept a subject ID as a substitute for record ownership. |
| `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py` | Capture and atomically delete exact profile-linked current/index projections while preserving household watermark and unrelated projections. |
| `apps/core/src/tuntun_core/services/search/route_authorization.py` | Keep ordinary invalidation unchanged; extend the complete profile graph/delete coordinator to compose the status repository and return exact deletion evidence. |
| `apps/core/src/tuntun_core/services/data_lifecycle/deletion.py` | Invoke the approved quiesce owner before session rows are cleared, keep the deletion job retryable on drain/destruction failure, and settle/release the lease only under the adopted transaction outcome rules. |
| `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py` | Orchestrate approved producer drain, provider finalization, exact source/status deletion, cleanup verification, and opaque same-UoW completion minting. |
| `apps/core/src/tuntun_core/services/identity/subject_revocation.py` | Add a profile-deletion-specific typed consumption path for the provider-route family; cloud route revocation stays identical and ordinary search invalidation is omitted only after authentic receipt consumption. |
| `apps/core/src/tuntun_core/bootstrap/action_memory.py` and `apps/core/src/tuntun_core/bootstrap/container.py` | Wire the adopted real owner and repository into production lifecycle composition; no fake callback, optional silent fallback, or test-only composition. |
| `tests/unit/search/test_status_writes.py` | Opaque authority, wrong-owner, forged/equal-copy, unclaimed, claimed, stale, and one-shot state-machine tests chosen by the adopted contract. |
| `tests/integration/search/test_search_status_bridge_transactions.py` | Real original-UoW commit/rollback/unresolved races between producer mutation and profile removal. |
| `tests/integration/data_lifecycle/test_profile_search_transaction.py` | Complete/incomplete coverage, exact current/index deletion, rollback, replay, and accounting/history preservation. |
| `tests/integration/data_lifecycle/test_export_delete.py` | Full `ProfileDeletionService` completion/replay and backup boundary with installed SearchStatus. |
| `tests/integration/identity/test_subject_revocation_handlers.py` | Authentic receipt consumption, forged/stale/wrong-subject/wrong-transaction rejection, and unchanged ordinary cascade behavior. |
| `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py` | Re-run the real connected deletion node unchanged except its already-scoped ownership marker sentinel. |

## Design gate 0: Adopt the missing lifecycle authority contract

**Files:**

- Review:
  `.superpowers/sdd/search-status-task3-repository-blueprint.md`
- Review:
  `.superpowers/sdd/search-status-revocation-parking-root-triage.md`
- Review:
  `.superpowers/sdd/search-status-revocation-preflight-root-triage.md`
- Record the adopted answer in a new ROOT-owned design/acceptance artifact before
  changing any production or test source.

**Interfaces:**

- Consumes the existing workflow-local `_OperationHandoff`, one-slot
  `_SearchStatusBridge`, `TransactionOutcome`, and profile-deletion action binding.
- Produces an approved authority contract. It does not produce code.

- [ ] **Step 1: Decide the issuer and target linkage.**

  The decision must name the one component allowed to turn an accepted
  `profile.delete` action into profile-search removal authority. It must specify
  how that component proves that an in-process `_StatusSlot` and its exact
  `SearchOperationKey` belong to the target profile. A raw `subject_id`, matching
  household, cleared session row, route lookup after deletion, or access to the
  global bridge is insufficient. State explicitly whether only a target-bound
  route/index qualifies, and what happens to a pre-route `starting`/`deciding`
  projection whose durable row has no subject field.

- [ ] **Step 2: Decide the live race and liveness behavior.**

  For each state below, adopt one exact result and owner:

  | State | Required decision |
  | --- | --- |
  | Issued but worker-unclaimed mutation | Which owner revokes it, what exact identity is compared, and how the delayed callback is rejected before any source write. |
  | Worker-claimed transaction | Whether deletion waits for commit/rollback/complete exit or returns the deletion job still open; an unresolved outcome must not be guessed. |
  | Active provider task | How cancellation, `_OperationHandoff` cleanup, provider finalization, and status drain are ordered; post-commit `SearchActiveTaskRegistry` cancellation alone is too late. |
  | No live slot after restart | Which restart/profile-deletion owner may remove the exact persisted projection and how it proves that no prior-process permit can still publish. |
  | Already terminal/cleanup-complete current or retained index only | How exact revision capture authorizes deletion without inventing cleanup, outcome, or replacement. |

- [ ] **Step 3: Decide cause and retry semantics without importing Gate B.**

  The answer must say whether existing `session_end`/privacy close ownership is
  sufficient or whether a new profile-deletion close cause is authorized. It must
  define whether an unresolvable live producer makes `profile.delete` fail closed
  and retry from the open job, or whether the caller waits for a bounded owner
  drain. It may not synthesize `interrupted`, `failed`, `no_web`, an audit receipt,
  or `cleanup_complete` merely to make deletion proceed.

- [ ] **Step 4: Approve the narrow completion seam.**

  After exact source/status deletion in the active profile-delete transaction,
  approve a private opaque value with these mandatory bindings:

  ```text
  issuer object identity
  non-reusable nonce
  exact profile UUID
  exact active AsyncUnitOfWork transaction UUID
  exact deleted route-ID tuple
  one-shot consumption state
  ```

  The cascade may consume that value only in the same active transaction and for
  the same subject. It authorizes only replacement of the duplicate ordinary
  `web_search` invalidation inside the provider-route family; it does not authorize
  any cloud-route omission or any other family omission.

- [ ] **Step 5: Stop if the decision is absent.**

  Expected result now: **BLOCKED BY MAJOR CONTRACT**. Do not write a boolean skip,
  direct SQL-only repair, optional callback, global bridge takeover, or test fixture
  workaround. Workstreams 1-6 remain non-executable outlines. After ROOT records
  an explicit adopted answer to Steps 1-4, a new or revised independently reviewed
  implementation plan must supply their exact interface signatures and code steps.

## Post-decision workstream 1: Complete RED acceptance matrix

**Files:**

- Modify: `tests/unit/search/test_status_writes.py`
- Modify: `tests/integration/search/test_search_status_bridge_transactions.py`
- Modify: `tests/integration/data_lifecycle/test_profile_search_transaction.py`
- Modify: `tests/integration/identity/test_subject_revocation_handlers.py`

**Interfaces:**

- Consumes the exact authority type/signatures approved in Design gate 0.
- Produces failing tests for every state below; it produces no production helper.

- [ ] **Step 1: Add opacity and ownership RED tests.**

  Add exact tests named for the adopted API which prove construction raises,
  equal-field/copy/old-process/wrong-task values reject, one issuance is one-shot,
  and a subject UUID or transaction UUID cannot substitute for the authority.

- [ ] **Step 2: Add real transaction-race RED tests.**

  Use actual `AsyncUnitOfWork` outcomes, not mocked rowcounts, for:

  - unclaimed producer permit revoked before worker claim;
  - claimed producer transaction commits, transfers its exact candidate, then
    removal re-captures that revision;
  - claimed producer transaction rolls back and removal uses only the unchanged
    committed revision;
  - commit/exit unresolved leaves profile deletion open/pending and source/status
    untouched;
  - delayed producer callback after deletion cannot recreate route, receipt,
    index, current pointer, or operation UUID.

- [ ] **Step 3: Add complete-coverage projection RED tests.**

  Extend the authentic profile-search chain so the real legacy installer reaches
  `search_status_coverage.state='complete'`, then cover:

  - target is current: delete exact route, receipt, consume marker, route index,
    current row, and only `search_status_household.current_*`; preserve
    `last_sequence`;
  - target is retained index only: delete that index without touching the newer
    current operation or household pointer;
  - target `cleanup_complete=1`: deletion remains allowed only through approved
    lifecycle authority and exact revision capture;
  - unrelated route/index/current and coverage marker bytes remain identical;
  - provider calls, reservations, cost ledger, audit receipts, and audit segments
    remain identical;
  - rowcount fault at each source/index/current/pointer step rolls back profile
    revocation and every search deletion in that UoW.

- [ ] **Step 4: Add completion-seam RED tests.**

  Prove genuine same-subject/same-transaction consumption revokes all cloud route
  purposes and does not call ordinary search invalidation. Prove copied, forged,
  already-consumed, wrong-subject, wrong-transaction, stale-transaction, and
  missing receipts reject with the whole UoW unchanged. Prove the ordinary generic
  cascade without a profile-deletion receipt still calls the strict ordinary
  invalidator.

- [ ] **Step 5: Run only the new nodes and retain their expected failures.**

  Exact node selectors must be copied from the adopted Design gate 0 source before this
  command is frozen; do not use `-k`. Expected: each new node fails for the missing
  production seam, while existing tests in those files remain unselected.

## Post-decision workstream 2: Adopted live producer authority

**Files:**

- Modify only the exact owner files selected in Design gate 0, expected to be
  `apps/core/src/tuntun_core/services/search/status_writes.py` and
  `apps/core/src/tuntun_core/services/search/operation_handoff.py` if ROOT adopts
  the existing handoff/bridge as issuer.
- Test: `tests/unit/search/test_status_writes.py`
- Test: `tests/integration/search/test_search_status_bridge_transactions.py`

**Interfaces:**

- Consumes the exact Design gate 0 issuer/target/race contract.
- Produces the exact Design gate 0 opaque removal authority and drain result. No signature
  is invented in this plan before approval.

- [ ] **Step 1: Implement only the adopted issuance path.**

  Reuse the existing lock, `_StatusSlot`, `_Attempt`, settlement future,
  `TransactionOutcome`, and candidate acknowledgement rules. Do not add another
  lease, background cleanup task, whole-process registry, or SQL to
  `status_writes.py`.

- [ ] **Step 2: Fence issuance before waiting.**

  Under the bridge lock, revoke the exact unclaimed attempt and prevent new body,
  cleanup, finish, or route-removal issuance before any await. Keep a claimed
  original retained until its transaction outcome and native exit are known.

- [ ] **Step 3: Resolve commit, rollback, and unresolved branches exactly.**

  A commit transfers only its stored candidate; a rollback preserves the previous
  cursor; unresolved keeps removal pending and issues no repository capability.
  Reject stale callback acknowledgement after profile projection deletion.

- [ ] **Step 4: Run Workstream 1 owner/race nodes.**

  Expected: all opacity, unclaimed, claimed-commit, claimed-rollback, unresolved,
  delayed callback, and wrong-owner nodes pass.

## Post-decision workstream 3: Exact same-UoW source/index/current deletion

**Files:**

- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`
- Modify: `apps/core/src/tuntun_core/services/search/route_authorization.py`
- Test: `tests/integration/data_lifecycle/test_profile_search_transaction.py`

**Interfaces:**

- Consumes the exact Workstream 2 authority and the existing complete profile route/
  receipt/consume graph.
- Produces an internal exact deletion result containing target route IDs and the
  captured status current/index identities. It is not cascade authority.

- [ ] **Step 1: Capture before deleting any canonical source.**

  In the active profile-delete UoW, capture every target route, receipt, consume
  marker, matching `search_status_route_index`, matching
  `search_status_current`, and `search_status_household` pointer/watermark. For
  exact incomplete coverage with no committed status row, preserve the incomplete
  marker and treat the status projection as absent; incomplete coverage with any
  committed current/index row remains corruption and fails closed. For complete
  coverage, compare exact operation key, admission sequence, turn, route, revision,
  phase, validation bit, receipt, and current/index relationship. Do not infer a
  target from household alone.

- [ ] **Step 2: Delete the exact target graph atomically.**

  Use exact predicates and require rowcount one for every expected route, receipt,
  consume marker, index, and current row. For a deleted current row, clear only the
  matching `current_operation_id/current_admission_sequence` pointer using its
  captured values; preserve `last_sequence`. For retained index only, do not touch
  the current pointer. Do not create a replacement or choose an older retained
  operation.

- [ ] **Step 3: Re-read and prove the post-state in the same UoW.**

  Require all target route/receipt/consume/index/current projections absent,
  unrelated bytes unchanged, the captured watermark unchanged, and the coverage
  row still valid. Verify accounting and audit/history rows are present and
  unchanged; do not delete or rewrite them.

- [ ] **Step 4: Run the complete-coverage and rollback nodes.**

  Expected: current, retained-index, cleanup-complete, unrelated-preservation, and
  every rowcount rollback node passes.

## Post-decision workstream 4: Opaque completion and subject revocation

**Files:**

- Modify: `apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py`
- Modify: `apps/core/src/tuntun_core/services/identity/subject_revocation.py`
- Test: `tests/integration/identity/test_subject_revocation_handlers.py`
- Test: `tests/integration/data_lifecycle/test_profile_search_transaction.py`

**Interfaces:**

- Consumes the Workstream 3 exact deletion result in the same active
  `AsyncUnitOfWork`.
- Produces/consumes the Design gate 0-approved opaque completion once.

- [ ] **Step 1: Mint only after same-UoW post-state verification.**

  Bind the private issuer identity, nonce, target profile, active transaction ID,
  and exact deleted route tuple. Retain the minting owner until cascade
  consumption. Do not expose a public constructor or structural protocol that a
  test/fake can satisfy with equal fields.

- [ ] **Step 2: Add a dedicated profile-deletion cascade entry.**

  Preserve generation validation, every required family, outbox enqueue, and
  after-commit signal. The provider-route family must run the existing cloud STT,
  reasoning, and TTS invalidations unchanged, then consume the authentic profile
  search completion instead of invoking ordinary web-search invalidation. Every
  other cascade caller uses the existing method and behavior unchanged.

- [ ] **Step 3: Preserve finalizer-first order in every destroy/replay branch.**

  The sequence is: approved live-owner fence/drain; profile revoke within the
  active destroy UoW; authentic provider-call finalization; exact source/status
  deletion; same-UoW verification and completion mint; typed cascade consumption;
  remaining profile cleanup; inventory closure; commit. A replay that already has
  an inactive profile must re-verify the committed post-state and must not mint a
  fresh completion for a different transaction merely from absence.

- [ ] **Step 4: Run the completion and cascade nodes.**

  Expected: genuine receipt passes; every forged/stale/cross-subject/
  cross-transaction/replay misuse rejects atomically; ordinary cascade behavior is
  unchanged.

## Post-decision workstream 5: Production owner composition

**Files:**

- Modify only after Design gate 0 approval:
  `apps/core/src/tuntun_core/services/sessions/manager.py`
- Modify only after Design gate 0 approval:
  `apps/core/src/tuntun_core/services/search/workflow.py`
- Modify: `apps/core/src/tuntun_core/services/data_lifecycle/deletion.py`
- Modify: `apps/core/src/tuntun_core/bootstrap/action_memory.py`
- Modify: `apps/core/src/tuntun_core/bootstrap/container.py`
- Test: `tests/integration/search/test_search_status_graph.py`
- Test: `tests/integration/identity/test_production_container_wiring.py`
- Test: `tests/integration/data_lifecycle/test_export_delete.py`

**Interfaces:**

- Consumes the Design gate 0-approved lifecycle owner, Workstream 2 authority issuer,
  Workstream 3 repository, and Workstream 4 profile-deletion cascade entry.
- Produces production composition with no optional fallback when controlled
  SearchStatus is installed.

- [ ] **Step 1: Pass the existing singleton bridge/repository through lifecycle composition.**

  The production `CoreContainer` already creates one `_SearchStatusBridge` and one
  `SqlSearchStatusRepository` before building the lifecycle provider. Wire the
  exact adopted owner, not a new bridge, fake callback, subject-only canceller, or
  second repository instance. An installed status graph with missing lifecycle
  owner must fail construction/readiness closed.

- [ ] **Step 2: Bind and quiesce before session-row revocation.**

  Apply the Design gate 0 subject-binding decision at the authenticated workflow boundary,
  then have `ProfileDeletionService` obtain the exact quiesce lease before calling
  `SqlProfileSessionRevocations.revoke_subject`. A failed or unresolved drain keeps
  the job open and performs no profile/source/status destruction. Session-row
  clearing cannot be used retrospectively as target proof.

- [ ] **Step 3: Prove full-service deletion and replay.**

  Use the real lifecycle action provider and authentic profile-delete binding.
  Assert exact status projection removal, watermark/history preservation, managed
  backup reconciliation, idempotent replay, and no late producer resurrection.

- [ ] **Step 4: Prove non-search/absent composition remains explicit.**

  If the adopted contract permits an absent SearchStatus build, require an exact
  absent-state object; never silently pass `None` in an installed build. The absent
  branch must retain current Task 1 identity and generic cascade behavior.

## Post-decision workstream 6: Candidate verification gates

**Files:**

- No source changes.
- Evidence: ROOT-owned raw terminal objects, exact task diff, and final hashes.

**Interfaces:**

- Consumes Workstreams 1-5 only after the design, exact interfaces, node selectors,
  and runtime budget receive separate approval and independent source review.
- Produces only verification evidence.

- [ ] **Step 1: Preflight exact focused profile/status/cascade nodes.**

  This proposal cannot name the new nodes until the authority interfaces exist.
  Freeze exact selectors after design acceptance, source review, and an independent
  timing preflight. Do not substitute whole-file runs or `-k` selections.

- [ ] **Step 2: Preflight exact lifecycle service regressions.**

  Do **not** run all of `tests/integration/data_lifecycle/test_export_delete.py`
  under the 180-second wrapper: that broad file was not preflight-authorized and
  its completion within this budget is not established. After implementation,
  select only the exact new/affected profile-search service nodes plus the exact
  connected deletion node, then obtain a fresh timing/runtime authorization for
  that frozen list.

- [ ] **Step 3: Re-run the exact connected acceptance selection.**

  ```sh
  bounded .venv/bin/python -m pytest -q -p no:cacheprovider \
    tests/integration/deploy/test_installation_ownership_connected_acceptance.py \
    tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py::test_completed_profile_delete_unlinks_every_managed_backup_archive \
    tests/integration/storage/test_production_owner_passkeys.py::test_passkey_revoke_consumes_action_bound_step_up_grant_once \
    --tb=short
  ```

  Expected: exit 0; exactly **six** selected nodes pass: four nodes from the new
  connected file, one deletion node, and one passkey node. The separate combined
  ROOT evidence count of eight also included the two package/head source assertion
  nodes below; neither deletion nor passkey is parameterized in this command.

- [ ] **Step 4: Run the two exact package/head source assertions separately.**

  ```sh
  bounded .venv/bin/python -m pytest -q -p no:cacheprovider \
    tests/unit/test_package_smoke.py::test_core_wheel_smoke_assertions_track_packaged_migration_head \
    tests/integration/storage/test_migrations.py::test_release_migration_graph_has_single_search_status_lifecycle_head \
    --tb=short
  ```

  Expected: exit 0; exactly two selected nodes pass. These nodes verify packaged
  migration/source assertions and are not part of the six-node connected command.

- [ ] **Step 5: Run exact static checks on approved changed paths.**

  Freeze `repair_paths` from the accepted Design gate 0 path list and actual test
  delta; do not include unrelated dirty-tree files.

  ```sh
  bounded .venv/bin/python -m ruff check --no-cache "${repair_paths[@]}"
  bounded .venv/bin/python -m ruff format --check --no-cache "${repair_paths[@]}"
  bounded env MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src \
    .venv/bin/mypy --follow-imports=silent \
    apps/core/src/tuntun_core/services/search/status_writes.py \
    apps/core/src/tuntun_core/services/search/operation_handoff.py \
    apps/core/src/tuntun_core/services/search/workflow.py \
    apps/core/src/tuntun_core/services/sessions/manager.py \
    apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py \
    apps/core/src/tuntun_core/services/search/route_authorization.py \
    apps/core/src/tuntun_core/services/data_lifecycle/deletion.py \
    apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py \
    apps/core/src/tuntun_core/services/identity/subject_revocation.py \
    apps/core/src/tuntun_core/bootstrap/action_memory.py \
    apps/core/src/tuntun_core/bootstrap/container.py
  ```

  Expected: all exit 0. The existing mypy unused-section note is informational.

- [ ] **Step 6: Freeze and review evidence.**

  ROOT records raw returned command objects, exact before/final hashes, and the
  exact task diff. Independent review must confirm the ordinary complete-coverage
  guard is unchanged, no fixture route was removed, no global coverage was marked
  complete, no boolean bypass exists, and every Design gate 0 authority
  requirement is visibly implemented and tested.

## Proposal self-review

- Spec coverage: this plan covers the observed duplicate-cascade failure, installed
  complete-coverage deletion, current/index/watermark consistency, history
  retention, live producer races, rollback/replay, opaque same-UoW cascade proof,
  production wiring, and connected acceptance re-run.
- Deliberate gap: Design gate 0's issuer/target/cause/retry contract is major and
  remains unadopted. This proposal does not pretend the profile-deletion table row
  grants that authority. No implementation task may begin until the gap is
  resolved and a new executable plan is accepted.
- Gate B: no task requires or invents terminal audit sources. If the adopted owner
  chooses terminalization rather than direct lifecycle projection removal, this
  plan must be revised after Gate B approval rather than executed as written.
- Executability: the later workstreams are prose coverage outlines with unknown
  interfaces and node selectors. They intentionally do not satisfy an executable
  implementation plan's no-placeholder requirement. After design adoption, ROOT
  must replace this proposal with or revise it into a separately reviewed plan
  containing exact signatures, code steps, node selectors, and preflighted runtime
  budgets before dispatch.
- Type consistency: existing names and signatures in this document match current
  source. New names are test descriptions only until Design gate 0 adoption.

## Handoff status

**Proposal saved; execution is not an available option.** ROOT/user must first
adopt the Design gate 0 lifecycle authority contract, including the authentic
subject-binding producer and persisted pre-route restart linkage. After that
decision, replace or revise this proposal with exact interfaces, implementation
steps, selectors, and preflighted runtime budgets; independently review that new
plan before transferring source/runtime custody.
