# I2 route lifecycle integration — source-only preparation

2026-09-23. Prepared for root alongside increment A. This report changes no
production or test source and authorizes no implementation/runtime gate. I2
remains a real, unfixed integration defect. No Python, imports, collection,
SQL execution, tests, static checks, Git, process discovery, external/installed
access, credentials or cleanup operations were performed. No child was created.
Only this report was written; source locations are worktree-relative.

## 1. Controlling inputs and conclusion

Read route-writer implementation review I2, workflow-validation root adjudication,
workflow-validation preparation §8, repository blueprint §§4,6,10, and private
bridge execution contract §§4–6 and its review corrections. The blueprint's
ordinary legacy removal is explicitly distinct from profile deletion. Nothing
here selects Gate B, terminal audit policy, completion success or restart policy.

The smallest faithful fix is an actual lifecycle-owner transaction, not an
extra DELETE in the current helper. It needs authorized outer fencing/draining,
distinct lifecycle permit issuance, exact source and revision retention, one
original UoW for finance/source/index/current/outbox mutation, and original
exit/acknowledgment. It has two supported ordinary-unsent outcomes:

| Target | Committed effect |
| --- | --- |
| Exact current new operation | Release genuine unsent finance, remove exact consume marker where applicable and route/index, CAS the same current row once to closing with route pointer null; preserve reservation, validation, operation/admission, cleanup pending and watermark. |
| Installed legacy route | Release genuine unsent finance and remove exact marker/source/index; no current-row mutation, invented admission, successor revision, watermark update or terminal/completion claim. |

Both variants can be implemented without terminal audit invention. A successful
removal is not successful full handoff cleanup: missing terminal proof still
leaves pending recovery and must remain observable as such.

## 2. Actual source findings

1. `services/search/route_authorization.py:980–1033` selects canonical route
   sources, runs `_release_proven_unsent_search_route_budget_in_transaction`
   (:899), deletes the exact consumed marker when required, then deletes only
   `runtime_settings` by canonical key (:1029). It has no status dependency,
   source fence or projection mutation. Its budget proof rejects sent/settled
   routes, preserves row-counted release and exact claim/marker checks; preserve
   those distinctions, including already-released consumed routes.
2. `SearchRouteTurnLifecycle.close_turn` (:559) accepts only turn ID/reason,
   opens its UoW at :565, selects routes, invokes that helper, schedules real
   revocation outbox effects and commits. Empty source selection rolls back.
   IDs/reason and SQL writer serialization are not lifecycle ownership proof.
3. **Current `_OperationHandoff._clean` already drains status before removal.**
   At `operation_handoff.py:533–546`, `_status_wait_attempt` runs before the
   early route-close UoW; `drained` gates subsequent scopes. `_request` (:441)
   synchronously closes/revokes the body and records causes; `_cleanup_owner`
   (:221) validates the actual cleanup owner/fallback task. Preserve these
   prerequisites. What is missing is retained owner/capability plumbing through
   `routes.close_turn`, exact target capture/claim and acknowledgment back to
   that same slot. `_direct` (:425) passes IDs alone, including late/direct close
   with no live lease; it cannot borrow or modify a replacement's slot.
4. `status_writes.py:63` has the discriminated-field source-fence value but no
   lifecycle issuer. `_mutation_value` (:672) supports body/cleanup/finish and
   always sets `_source_fence=None`. `_worker` (:717) assumes the bridge's one
   current live slot. `_candidate_values` (:318) rejects `effect='removed'`;
   `_candidate` (:353) has no removal event, and `_ack` (:767) assumes every
   commit yields a non-null operation cursor. A legacy deletion cannot be
   shoehorned through any of those assumptions.
5. `adapters/sqlcipher/search_status_repository.py` has start/reservation/route
   binds and limited transitions, **no** `remove_route_source_in_uow`.
   `transition_in_uow:640` permits only body decision/refresh. `_household:1112`,
   `_same_copy:1085`, `_prove:1295` and `_state:1375` correctly reopen and reject
   damaged relations; they must not repair the dangling projection on reads.
6. `test_search_route_persistence.py:505` drives real reserved routes and
   genuine optional consume, then real close/outbox. Its two variants assert
   index count zero (:594) and current `(closing, None)` afterward. Review I2
   records both failing at index count one. This report did not rerun them or
   infer the later assertion passed. The fixture teardown merely releases its
   lease (`tests/fixtures/search_status_owned.py:157`); it is not cleanup proof.

## 3. Minimum implementation sequence

### A. Finish the prerequisite graph, then add the private lifecycle owner

Use the root-adopted same-process lifecycle/bridge/repository identities from
increment A, with the actual trusted clock and worker facet. No optional status
argument, throwaway bridge, public observer authority, fresh admission or new
cleanup task. Frozen route-owned files remain untouched until root releases
their ownership and supplies current final hashes.

Keep `_request`'s immediate native close and cause-generation semantics. The
real outer caller establishes its exact authorized scope, closes matching
unclaimed production synchronously, then awaits only already-bound/claimed
originals through complete exit/ack. Keep this fence effective across entry
to the later mutation UoW. Unknown/incomplete original outcome prevents removal;
source absence cannot clear it. Do not wait for that original inside the new
writer transaction, join the enclosing conversation task, or run loop-affine
admission checks in a worker.

For a live record, use its actual `_Cleanup.owner`/fallback identity and the
acknowledged cursor transferred by the drained original. For direct historical
ordinary close, retain an invocation-local capability issued by the genuine
authorized close path; no `_Record`/lease reconstruction, and no touching a
different live slot. Before-admission/no-route close can do its genuine existing
resource cleanup without fabricating a status mutation. A dangling index with
no source is corruption, not an authorized empty target.

Add a private lifecycle facet of the same bridge with the existing
claim/original-binding/outcome mechanics. It must support a legacy source-only
attempt without a start token or current cursor; it is not a public
`make_lifecycle_permit(ids)` or `pre_cancel(ids)` service. Preserve exact
identity/task checks on loop side and only bounded claim state on worker side.

### B. Capture the exact target after authorized drain, within the mutation UoW

Open one native original UoW under the still-effective outer fence. Revalidate
actual authorization and select each exact canonical route contract, index
discriminator/revision, and current relation where applicable. Require complete
coverage, exact household/route/turn/reservation/session relation and no receipt.
Validate authentic accounting before release. Do not use household winner
selection as target ownership and do not fetch a newer revision to rescue an
older producer permit.

If loop-side issuance needs worker results, return only explicit primitive
descriptors (canonical bounded source bytes plus UUID/number/null fields).
Construct the private discriminated `SearchStatusSourceFence` in owner plumbing;
never return a validated `SearchOperationKey`, private permit, DB handle or UoW
handle from the worker. Retain the captured contract as well as the revision
fence across that await. Reopen and compare both in the writing callback of
the **same** original; drift rejects the entire mutation. The lifecycle owner
may later reconcile afresh as a new event, never refresh a stale body token.

For current-new, capture exact key + route + equal current/index revisions;
the retained actual live cursor must agree when there is a matching live owner.
For legacy, require exactly legacy household/route key + index revision, with
operation key/current revision absent. A retained non-current new index is not
the legacy variant; ordinary-unsent support cannot silently apply profile
deletion rules to it.

### C. Claim once before finance or any associated write; mutate atomically

Bind the genuine lifecycle permit to the original active transaction. In its
writing callback claim before provider-call finalization, reservation release,
consume-marker deletion, route/index/current/outbox mutation (and, for consent
or privacy wrappers, before their earlier associated mutation). Revalidate the
same authorized target; reuse/extract existing pure checks and authoritative
release kernel, not fake release evidence or an observer repair.

The orchestration must inspect the intact source/index/current relation before
deleting it. Keep pre-proof, genuine release and `remove_route_source_in_uow`
in one callback/UoW. The repository removal can reopen released accounting
while the route and consume marker still exist; then exact marker/source/index
removal and current CAS occur together. Do not delete the source first and
attempt `_household`/`_prove` against the temporarily dangling relation. No
commit or acknowledgment occurs between these stages.

Current-new removal uses the blueprint's single CAS: captured household +
operation + admission sequence + revision + exact route, receipt absent,
cleanup pending; set phase closing, clear route pointer, advance r to r+1 and
record trusted transition time once. Preserve reservation and validation and
all ownership/admission fields. Require one exact new-index DELETE and one
canonical source DELETE whose unchanged captured contract was revalidated.
The deleted index gets no successor revision. Do not first transition to
closing in a separate transaction and then refresh the removal revision.

Legacy DELETE includes household, route ID, captured index revision,
`ordering_kind='legacy_issue_time'`, operation/sequence/phase/validation NULL,
receipt NULL. Require exactly one index and one source row. Do not mutate a
current row even if this household has one, or change its watermark.

Keep all existing financial rows, `budget.turn` binding, audits and unrelated
consume markers. Consumed-unsent cancels exactly its claim-begun call and
deletes exactly its marker. Sent/ambiguous/settled work is retained for its
existing reconciliation path, including both receipt outcomes. Malformed
claim/source/accounting is a failure, not the legitimate not-proven-unsent
classification that the existing helper may omit from deletion.

The blueprint's allowed phase names do not override financial proof:
validating requires successful settled accounting and validation monotonicity,
so current genuine validating data cannot be made unsent by a phase-only test.
Failed/interrupted preservation requires its actual approved audit; leave
unsupported cases pending rather than creating positive source fixtures.

Before recording a candidate, reopen the surviving route-less current relation
with its real released reservation. The existing accounting verifier supports
route=None and retains reservation/request/attempt/call proof; exercise both
consumed and unconsumed results. For legacy, verify exact deletion and unchanged
unrelated/current/watermark relations without inventing an operation cursor.
Selection subsequently reopens normal surviving sources, never repairs them.

### D. Original exit and acknowledgment, including delivery failures

The same actual outer owner performs commit, full original exit and ack. Follow
the lexical original handling already present in `_SqlSearchRoutePersistence`
(`bootstrap/container.py:1725–1798`): partial entry, bind failure, worker failure,
commit cancellation, lost delivery, exit recovery and opaque secondary notes
cannot change the primary error or fabricate rollback. A callback result alone
does not update a cursor.

Current removal acknowledgment transfers exact r+1/closing/cleared-route to the
matching cleanup slot. Legacy acknowledgment resolves only the removed exact
source fence; it cannot retire or overwrite an unrelated operation. A deleted
projection has no revision after deletion. Unknown remains pending; affirmative
rollback leaves source/index/current/finance/outbox and committed cursor intact.
Do not reuse the body's active/not-closing retry path for lifecycle owners.

Keep revocation outbox writes in this original transaction and existing
after-commit signals. Signal failure does not erase a known committed removal.
Repeated close after acknowledged deletion may be a genuine no-target operation;
it is not evidence that an earlier unresolved original rolled back.

## 4. Consent and other entered-UoW boundaries

`SearchRouteConsentRevocationHandler.apply_in_uow:1900` discards auth and calls
`SqlSearchRouteAuthorizations.invalidate_subject_purpose_in_uow:1805`; both
already receive an entered UoW. `ConsentService._revoke_in_active_uow:434–503`
appends replacement consent at :490 before this handler. The real coordinated
caller is `IdentityMutationCoordinator.revoke_consent:1166` → `_run:1169`,
which enters `_scope.open` then consumes authentication at :1177. Inserting a
drain in the handler is therefore too late.

Required sequence: actual authentication/subject/consent preflight at the outer
owner, complete that read-only original's exit, establish retained cancellation
scope/fence and drain; then enter the mutation original, revalidate the exact
preflight and still consume authentication, replace consent, release/remove
routes/projections, append audit and enqueue outbox atomically. Claim associated
lifecycle ownership before the first of those mutation writes. Authentication
or target drift rolls everything back. Do not split/commit the existing auth
consumption into a preliminary authority transaction.

Concrete authentication source is `services/auth/local.py:684`:
`LocalAuthenticationService.consume_in_uow` loads the real grant, checks current
subject/recovery authority, unconsumed state, issue/expiry times and exact action
binding, then `_consume_current_grant`. There is no matching non-consuming
revocation preflight in `identity/consent.py`'s `AuthenticationPort`. A faithful
candidate is to extract those checks into private read-only grant validation
used by both a narrow outer revocation preflight and the original consumption;
retain opaque exact grant/authority/command/consent-version identity and repeat
all checks in the mutation UoW. This is a **new internal interface requiring
root adjudication**, not an existing authorization path already established by
this report. Existing `require_consumed_context_in_uow:722` proves a different,
already-consumed state and cannot stand in for it.

Standalone `ConsentService.revoke` must preflight before `_scope.open`; its
active-UoW branch and `revoke_in_uow` must require the genuine outer preparation.
Unprepared entered callers reject before any associated mutation; they never
wait, skip status coupling or infer authority from IDs/an arbitrary AuthContext.
Support for authentic preconsumed standalone callers must be specified against
their real authentication owner, not achieved by accepting copied DTOs.

`PrivacyRouteReceiptRepository.revoke_turn:420` opens its transaction at :460
and deletes privacy receipts at :446 before shared search cleanup (:453).
Its genuine caller must preflight before entry and preserve same-UoW receipt,
route, index and current effects. No production call to `.revoke_turn` was found
in the bounded caller search; this does not grant new authority to that API.

`ProviderRouteSubjectAuthorityRevocationHandler.revoke_in_uow`
(`identity/subject_revocation.py:358–387`) also invokes the same search
invalidation inside an already-owned transaction. Inventory and thread its
authentic outer preparation; do not leave a status-optional path. Profile
deletion's `_destroy_profile_search_dependencies:2853` already finalizes real
provider work before its distinct `destroy_profile_search_evidence` call;
`_destroy_with_subject_revocation_cascade:2877` opens before its authority checks.
Its exact-current/retained-index/route-less and receipt-destruction obligations
remain separate implementation work, not covered by ordinary removal here.

## 5. File/caller ownership inventory for a later brief

Production paths below start at `apps/core/src/tuntun_core/`.

| File | Exact affected seam or coupling |
| --- | --- |
| `services/search/status_writes.py` | Source-fence validation; owner-only lifecycle issuance/bind/claim/candidate/ack and legacy removed outcome; same bridge/facet. |
| `services/search/operation_handoff.py` | `_Routes` port, `_request`, `_status_wait_attempt`, `_clean`, `_direct`, invocation-local direct close and exact live cursor transfer. Preserve owner/fallback and cause generations. |
| `services/search/route_authorization.py` | `SearchRouteTurnLifecycle` construction/close shell; shared proven-unsent helper; `invalidate_subject_purpose_in_uow`; `SearchRouteConsentRevocationHandler`. |
| `adapters/sqlcipher/search_status_repository.py` | Add required `remove_route_source_in_uow`; exact target read/revalidation and current/legacy predicates, candidates and surviving proof. No read repair. |
| `services/search/workflow.py` | `SearchRouteTurnLifecyclePort`, construction and `close_turn:989` forwarding of actual handoff-owned context as needed. |
| `bootstrap/container.py` | Production route lifecycle at :3157; search consent handler at :3985 and subject-revocation graph. Reuse adopted process bridge/repository; coordinate with A owner. |
| `services/identity/consent.py` | Authentication/preparation port; coordinator `revoke_consent`/`_run`; standalone/entered revoke paths; cascade forwarding. |
| `services/auth/local.py` | Narrow source-backed non-consuming preflight extraction and unchanged same-UoW grant consumption, only if root adopts the seam. |
| `services/privacy/route_receipts.py` | Authorized outer preflight and transaction-wide first-write ordering for `revoke_turn`. |
| `services/identity/subject_revocation.py` | Entered search invalidation port and `ProviderRouteSubjectAuthorityRevocationHandler` forwarding; outer owner coupling. |
| `adapters/sqlcipher/data_lifecycle.py` | Coupling inventory only: actual deletion outer owner/subject cascade; distinct stronger removal, backup/accounting/audit obligations remain open. |
| `bootstrap/lifecycle.py` | Coupling inventory only: budget recovery/old-session cancellation before readiness, genuine restart owner and coverage barrier remain open. |
| `services/search/receipts.py` | Read-only verified-accounting dependency; no planned ordinary-removal policy or receipt-writer rewrite. |
| `workflows/conversation.py:502` | Actual facade close caller; retain admitted-turn ownership and existing cleanup error/cancellation behavior. No public lifecycle capability constructor. |

No production caller of the shared ordinary helper outside route authorization
and privacy receipt revocation was found. Profile destruction uses its separate
helper; subject revocation reaches the ordinary helper through search invalidation.
These findings are a call-site inventory, not full caller acceptance.

## 6. Genuine test requirements and reusable sources

1. Keep both existing I2 assertions in
   `tests/integration/search/test_search_route_persistence.py`
   `test_turn_lifecycle_releases_real_unsent_route_and_preserves_status_integrity`
   (consumed false/true). Wire actual owner preflight rather than direct ID-only
   success. Add exact revision +1, unchanged reservation/validation/watermark,
   real original exit/ack cursor, provider/marker/outbox checks and read-only
   selection of route-less closing. Do not force full cleanup success to make
   the route-removal suboperation pass.
2. Add an actual predecessor unsent recipe in
   `tests/integration/search/test_search_status_persistence.py`, using its
   migration0022 `legacy_database` and shared production source kernels before
   migration/barrier. Existing `_prepare_route:280–376` proceeds through genuine
   consume **and mark_sent**, so `settle=False` alone is NOT an unsent fixture.
   Deliberately stop a factored predecessor recipe before consume or after
   consume-before-send, then migrate/install once. Remove through the genuine
   ordinary lifecycle owner, checking exact legacy predicates, fallback source
   order/empty proof and no current/watermark changes. Test another valid current
   operation in that household remains unchanged when obtainable authentically.
3. Atomic fault tests in route persistence/status mutations or a dedicated
   lifecycle test file: original rollback and real zero-row faults at release,
   marker DELETE, canonical source DELETE, exact index DELETE and current CAS.
   Every fault restores finance/call/marker/source/index/current/outbox together;
   cursor does not advance. Include canonical-source drift, cross-household,
   wrong discriminator, changed index/current revision, unexpected receipt,
   extra call/marker/ledger and already-released consumed marker integrity.
4. Extend `test_search_status_bridge_transactions.py` and lifecycle-shell tests
   with queued-unclaimed rejection; claimed writer barrier with no removal UoW
   entry until actual original exit/ack; lost committed delivery transferring
   exact cursor; rollback preserving fence; unknown/incomplete exit keeping
   pending; partial entry/bind/commit/exit/ack faults; copied/foreign/wrong-task
   lifecycle capability; legacy no-live-slot acknowledgment; unrelated live-slot
   preservation. Use actual native UoWs, not fabricated outcome DTOs.
5. Preserve `test_search_operation_handoff.py` owner/fallback/self-join,
   error→cancel cause, new wide-scope and late/direct replacement assertions;
   combine with `test_search_operation_budget_drain.py` real reserve barrier and
   `test_search_operation_engine_handoff.py`. A constructor fix from A alone
   does not validate these lifecycle behaviors. A missing audit must still
   produce pending status, not rewritten CLOSED/completion success.
6. Migrate applicable `test_search_revocation.py` scenarios to real owner/source
   setup: same-transaction consent/release, rollback/no-outbox, consumed-unsent
   exact-marker deletion/replay, post-proof CAS loss, settled retention and
   actual reconciliation replay. Existing tests such as :505 seed budget SQL,
   call old route-persist signatures and supply `Receipt`/`object()` auth to the
   entered handler; they are useful financial/forwarding cases, not genuine
   outer-authorized status integration. Add an actual coordinator/auth grant
   test with preflight denied/expired/consumed/wrong binding causing no fence,
   and changed grant/subject/consent version after preflight causing rollback.
   Cover active-UoW and standalone refusal of unprepared work and show no drain
   while the mutation transaction is held. Pair with `tests/unit/identity/`
   `test_consent.py` and `test_subject_revocation.py` forwarding regressions.
7. Preserve settled answered/rejected retention in
   `test_search_receipts.py` and sent retention in route persistence; first
   establish their real source/receipt-owner dependencies. Extend
   `tests/unit/privacy/test_route_receipts.py` plus genuine SQL integration for
   privacy first-write ordering/atomic rollback. Inventory profile deletion
   `tests/integration/data_lifecycle/test_export_delete.py` and restart callers
   separately; ordinary tests cannot certify their stronger obligations.

No test was executed. All newly listed cases are required work, not evidence of
coverage or a statement that upstream first-pass/receipt/terminal prerequisites
already exist. Retain failed authentic gates until their actual owner is wired.

## 7. Small internal decisions for root and non-decisions

1. Adopt a required private lifecycle-owner context passed through the existing
   turn-close/invalidation plumbing, with a same-bridge lifecycle facet. The
   issuer must be the actual authorized outer caller. Use separate legacy
   source-only attempt state, never a dummy start/cursor or another bridge.
2. Adopt two candidate outcomes: surviving-current cursor r+1 with cleared
   route; legacy removed-source acknowledgment with exact retained fence and
   no successor cursor. Extend validation/ack explicitly, retaining existing
   body and one-shot finish rules. A consent scope can contain multiple exact
   routes: its owner retains per-target attempts/candidates only for its one
   original until exit/ack, not a durable history registry. Do not commit or
   partially acknowledge each target before the common original exits; define
   that private batch bookkeeping explicitly in the implementation brief.
3. Adjudicate the narrow non-consuming authentication preflight described in
   §4 and the exact authority-bearing caller for direct/standalone revocation.
   These are prerequisites, not permission to turn IDs or existing entered
   authentication into pre-entry authorization. Source-only inspection here
   establishes the missing seam, not a completed security review of its design.

The first useful implementation order is live ordinary close + legacy ordinary
owner/atomic removal + genuine tests, then authenticated consent/privacy/subject
outer callers using that same removal core. Intermediate changes are not full
integration acceptance and cannot leave a production bypass in entered callers.
Root must release the concrete owned files and genuine runtime gates separately.
No new terminal source, no_web/failure/interruption audit, cleanup_complete,
profile policy, restart completion, publication/read API/UI, installed/home,
Phase1 or broader acceptance is supplied by this report.
