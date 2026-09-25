# Search Status Task 3 — persistence implementation preflight

2026-09-22. Bounded static/source-only preflight. No runtime, import, SQL,
Alembic, test, network, or Git mutation was performed. This report separates
observed facts from proposed Task 3 ownership. It does not approve Gate B or
authorize implementation.

## Result

Task 3 is **not implementable with its listed paths and four repository methods
alone**. The durable schema/legacy reader can be prepared, but correct ongoing
index coverage additionally owns the actual reservation, route, receipt, route
removal, and pre-readiness recovery seams. The smallest current path additions
are:

- `apps/core/src/tuntun_core/services/budget/guard.py`
- `apps/core/src/tuntun_core/services/search/route_authorization.py`
- `apps/core/src/tuntun_core/services/search/receipts.py`
- `apps/core/src/tuntun_core/bootstrap/lifecycle.py`
- `apps/core/src/tuntun_core/bootstrap/container.py`

No `provider_calls` writer change is presently required: the index can retain
the exact reservation/route references and reopen the call and ledger as source
truth. The existing receipt verifier already checks those relationships. There
is also no current SearchReceipt deletion writer; the sole direct deletion of a
`search.route.authorization.*` source is centralized in the search route release
helper described below. Despite its name, that helper also deletes an already
finished **settled** route; the resulting receipt/source ambiguity is a Task 3
scope-adoption blocker documented below.

Task 3 also needs narrow source-link methods in addition to the four listed
methods. Without them, either GET must rescan/repair storage, or producer writes
can commit without their index write; both contradict the plan.

## Migration graph fact and ownership gate

| Fact | Static evidence | Consequence |
| --- | --- | --- |
| The Git-tracked graph ends at `0014_argon2id_human_credentials`. | `apps/core/migrations/versions/0014_argon2id_human_credentials.py:6-9`; `git ls-files apps/core/migrations/versions` ends at `0014`. | This is only the last committed/tracked revision. It is **not** the last source-released/accepted migration and must not be used as Task 3's parent. |
| The complete on-disk graph is one linear chain through accepted source head `0022_owner_approval_evidence`. | `apps/core/migrations/versions/0022_owner_approval_evidence.py:7-10` declares revision `0022_owner_approval_evidence` over `0021_child_memory_locators`; the static revision/down-revision scan has no second head. Root accepted the exact migration component SOURCE/OFFLINE at `.superpowers/sdd/owner-approval-evidence-schema-root-final.md:3-21`, and accepted/froze the complete increment at `.superpowers/sdd/owner-approval-source-acceptance.md:1-6,46-55`. | The current authoritative working-tree parent for `search_status_lifecycle_v1` is `0022_owner_approval_evidence`, provided the full graph is unchanged when Task 3 actually begins. |
| Revisions `0015` through `0022` are untracked but source-accepted, uncommitted and undeployed. | `git status --short -- apps/core/migrations/versions` reports those files as `??`; acceptance explicitly says uncommitted/undeployed (`owner-approval-evidence-schema-root-final.md:3`) and source acceptance rather than commit/install (`owner-approval-source-acceptance.md:3-6`). The accepted manifests pin `0022` to SHA-256 `9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d` at `owner-approval-evidence-schema-accepted.sha256:1` and `owner-approval-root-final-inputs.sha256:8`. | Untracked status is not evidence of an unaccepted Task1B candidate. Task1B did not own migration-source edits and has returned runtime; root currently owns runtime for independent checks. Future Task 3 still must obtain sole migration-writer ownership and re-read the entire graph/hash immediately before creating its revision; any changed head or second head changes/stops that task. |

Fresh static hashing in this correction independently matched the accepted
`0022` hash above and its parent `0021_child_memory_locators`. Root's separately
reported fresh rehash/full-read evidence (`e8e0d3` / `6c55c4`) reaches the same
classification. This corrects terminology and present authority only; it is not
a commit, installed acceptance, or new release.

The migration should create only schema and an explicit incomplete coverage
state. `upgrade_encrypted` currently holds the exact writer transaction only for
`command.upgrade(..., "head")` (`adapters/sqlcipher/migrations.py:468-539`). It
does not possess the application budget-evidence verifier or recovery owner.
Authentic legacy installation therefore belongs to the quiesced application
startup owner below, not to GET and not to an unverified Alembic data copy.

## Actual source/writer map and required ownership

| Obligation | Actual current producer/repository function | Exact source | Needed Task 3 modification or missing interface |
| --- | --- | --- | --- |
| Allocate a new operation only after exhaustive legacy coverage, with a household monotonic sequence and late-writer protection. | No current producer; planned `SqlSearchStatusRepository.start_in_uow`. | Existing UoW already provides `BEGIN IMMEDIATE` and SQL execution at `adapters/sqlcipher/unit_of_work.py:41-116`; async serialization and `run_sync` are at `adapters/sqlcipher/async_unit_of_work.py:302-358`. | `start_in_uow` must first require the complete coverage marker, allocate sequence and operation row in the same transaction, and update the household latest pointer only by a monotonic predicate. No new UoW primitive is evidenced as necessary; use the existing protocols unless a concrete facade consumer is added. |
| Attach the reservation before a route exists, so a crash cannot make reserved cost look absent. | `BudgetGuard.reserve`; its single transaction inserts `budget_reservations` and the authenticated household/turn binding `budget.turn.<reservation>` before commit. | `services/budget/guard.py:94-115,176-251`. | Add this path to ownership. Pass the exact `SearchOperationKey` into the web-search reservation call and call a new `bind_reservation_in_uow(db, *, key, reservation_id, recorded_at)` inside `reserve_locked`. Inferring the operation from only household/turn is insufficient against an older late writer. Non-search budget categories remain unchanged. |
| Attach exact route and reservation references atomically with route persistence. | `SqlSearchRouteAuthorizations.persist_issued_in_uow` verifies the reservation and inserts the canonical route setting without committing. | `services/search/route_authorization.py:1102-1145`. | Add this path to ownership. Add an exact-key route-persistence form (or required keyword on the existing form) that calls `bind_route_in_uow(uow, *, key, route_authorization_id, budget_reservation_id, issued_at)` in the same caller UoW. It must compare key household/turn to the route and reject a stale key; a lookup of merely the latest household row would violate late-writer fencing. |
| Reopen a legacy route without inventing order or household. | Canonical route parser plus exact persisted route. The route contains household, turn, session, request/attempt/reservation IDs and `issued_at`; storage uses `updated_at=issued_at`. | `services/search/route_authorization.py:643-658,1109-1140`. | Inventory every `search.route.authorization.*` key in bounded pages; require suffix UUID = parsed `route_authorization_id`, canonical parse, `purpose=web_search`, exact reservation and `budget.turn.*` household/turn/request/attempt linkage. Order legacy candidates only by `(issued_at UTC, route UUID.bytes)` and keep `admission_sequence=None`. Never use `runtime_settings.updated_at`, settlement order, or UUID text as chronology. |
| Verify legacy call/settlement/ledger evidence. | `ControlledSearchReceiptStore`'s terminal verifier checks reservation, the sole provider call, request commitment, provider usage receipt, price snapshot, cost ledger, exact charge and settlement time. | `services/search/receipts.py:301-434`. The source writers are `ProviderCallRepository.finish` at `services/providers/call_repository.py:170-291` and `BudgetGuard._settle_locked`/`settle` at `services/budget/guard.py:438-650`. | Reuse/extract this verifier; do not duplicate a weaker SQL join in the status repository. Make a public caller-UoW/source-verification seam that returns only the exact receipt/route/reservation/call/ledger IDs and their source-defined times. There is no receipt-commit timestamp: `SearchReceipt.occurred_at` is the settlement time (`services/search/receipts.py:237-260`), so label it accordingly. Reversed settlement order must not change route issue ordering. |
| Find and validate an optional SearchReceipt. | Receipt keys are `search.receipt.<turn UUID>` and `ControlledSearchReceiptStore.record` reopens the route, verifies terminal settlement, inserts immutable canonical receipt, then commits. The receipt requires one route/reservation/settlement per pass. | `services/search/receipts.py:151-199,467-514`; `packages/contracts/src/tuntun_contracts/search.py:279-315`. | Add this path to ownership. Expose canonical receipt parsing/verification to the repository, require key suffix = receipt `turn_id`, exact turn = route turn, and (for current controlled mode) exactly the route/reservation/ledger IDs verified by the terminal source. An orphan or malformed receipt is `SearchStatusSourceUnavailable`, not an ignored row. |
| Attach receipt/outcome atomically with the real receipt source. | `ControlledSearchReceiptStore.record` owns the UoW and commits immediately after `_insert_or_require_same_receipt`. | `services/search/receipts.py:166-199`. | Inject the status-source writer and call new `bind_receipt_in_uow(uow, *, route_authorization_id, receipt_id, decision_code, occurred_at)` after immutable receipt insertion and before the existing commit. Looking up the operation through the already bound route is safe; an absent/mismatched binding fails the receipt transaction. The public receipt ID remains a SearchReceipt ID, never an audit ID. |
| Remove a route source without leaving a dangling index or receipt relationship. | `release_and_delete_proven_unsent_search_routes_in_transaction` calls a helper that accepts either an already-finished released reservation **or an already-finished settled reservation**, then unconditionally deletes the route setting. It is reused by turn close, subject-purpose invalidation, privacy-turn receipt revocation, and profile deletion. | Terminal acceptance is `services/search/route_authorization.py:734-776`; deletion is `:825-864`; callers are `:553-584`, `:1317-1339`, `services/privacy/route_receipts.py:420-463`, and `adapters/sqlcipher/data_lifecycle.py:1978-1989`. | Add the central helper path to ownership, but do not yet assign `remove_route_source_in_uow` semantics to the settled branch. Settled-branch source/index coupling can be implemented only after the terminal `(route, SearchReceipt)` lifetime question below is answered by the lifecycle owner. Never delete an audit-chain row. Centralizing the eventual index hook may avoid caller edits, but this preflight does not grant authority to retain or delete either source. |
| Preserve `validation_entered` and CAS revision. | No durable writer exists; `TwoPassSearchOrchestrator` enters source validation after first-pass return and before validating candidates. | `services/search/two_pass.py:183-218`; citation validation/receipt publication at `:238-291`. | The listed `transition_in_uow` must CAS household + operation UUID + admission sequence + expected revision and treat an equal-value transition as a real revision rule, not a blind overwrite. Task 8/9 owns wiring the exact validation boundary; Task 3 must supply the callable interface and persistence tests, not claim this producer is already connected. |
| Install and recover before readiness under the existing single writer. | `StartupTurnRecovery.recover_before_ready` owns the process lease and runs restart cleanup; its sequence settles ambiguous/open attempts and cancels old sessions. `BudgetReconciliationSupervisor.start` runs it before `drain_before_ready` and readiness. | `bootstrap/lifecycle.py:133-145,241-294,386-443`. Production composition constructs it at `bootstrap/container.py:2482-2528`, and `CoreContainer.start` awaits the budget lifecycle before later runtimes at `:3072-3107`. | Add both bootstrap files to ownership. Inject one `SearchStatusStartupRecovery`/port built with the exact shared UoW factory, repository, budget evidence and clock. After existing ambiguous-budget reconciliation, run legacy installation and pending-operation reconciliation while the process lease is held and before readiness. Missing/incomplete coverage, malformed/orphan sources, or an expected missing source withdraw readiness; startup may retry the owned idempotent installation, but GET may not write. |
| Recover a nonterminal operation without replaying provider work or citations. | Existing restart owns budget cleanup and session cancellation only; there is no search-status recovery producer. | `bootstrap/lifecycle.py:247-271`; no citation registry is part of this restart path. | Add a repository recovery query that reopens the exact reservation/route/call/ledger/receipt, preserves the durable validation marker, and performs no provider/citation work. It may prove released/settled source state, but terminal publication of a pre-decision interruption is authority-blocked as described below. |

## Settled-route deletion is an existing source-coupling gap

This is not merely a misleading helper name. The inner helper returns normally
for a route-bound reservation whose transport is `finished` and whose state is
`settled` with non-null charge and settlement time
(`services/search/route_authorization.py:763-776`). Its caller then deletes the
route without checking for a SearchReceipt (`:854-863`). All four direct entry
points can reach that branch: turn close (`:553-584`), consent/subject-purpose
invalidation (`:1317-1339`), privacy-turn receipt revocation
(`services/privacy/route_receipts.py:420-463`), and profile deletion
(`adapters/sqlcipher/data_lifecycle.py:1978-1989`).

A natural receipt-producing path can therefore create the exact orphan that
Task 3 must reject. Both answered and limitation outcomes record the immutable
SearchReceipt before returning (`services/search/two_pass.py:253-291`). The
conversation marks the controlled answer presented only after synthesis/play;
an error or cancellation after receipt commit but before that mark invokes
`close_turn` (`workflows/conversation.py:460-503`). Receipt creation itself
requires terminal settlement evidence, so route cleanup accepts the settled
branch. No production `search.receipt.*` deletion writer or receipt check exists
in that route-deletion transaction. Thus the current static path can leave the
receipt retained after deleting its referenced route; it is not guarded by
another repository.

The existing tests do not close this gap. Route lifecycle tests prove deletion
of `reserved/not_claimed` and retention of a consumed in-flight route, but do
not exercise an already-settled route
(`tests/integration/search/test_search_route_persistence.py:428-508`). The real
receipt test proves a settled route plus SearchReceipt persists and reloads,
but never runs cleanup (`tests/integration/search/test_search_receipts.py:221-247`).
The privacy revocation route test and profile-deletion inventory seed only
unsent routes (`tests/unit/privacy/test_route_receipts.py:351-375`;
`tests/integration/data_lifecycle/test_export_delete.py:1661-1693,5658-5714`).
Accordingly this is a statically evidenced, untested orphan path, not a
test-proved supported terminal lifecycle.

The accepted sources point in the opposite direction without supplying the
missing deletion contract: the controlled-web plan says consent revocation
deletes still-unconsumed authorizations while consumption-first work is settled
(`docs/superpowers/plans/2026-08-27-tuntun-phase1-controlled-web-execution.md:585`),
and the Search Status design requires a receipt committed before later
cancellation/privacy/session end to remain the exact historical receipt
(`search-status-design-draft.md:77-80,164-167`). That design also says index rows
are source-coupled and cannot force source retention (`:43-45,53`). These facts
prove the ambiguity; they do not authorize Task 3 to change source retention.

**Minimal design question before Task 3 scope adoption:** which already-approved
lifecycle governs a terminal settled `(route, SearchReceipt)` pair at turn
close, consent/privacy revocation, and profile deletion, and what single
transaction records that lifecycle? Until the responsible lifecycle owner
answers, Task 3 may reject an orphan during installation/read, but may not
silently define settled-route retention, coupled receipt removal/tombstoning,
or settled index-removal behavior.

### Minimal repository interface correction

Keep the four planned methods, but add these source-coupling operations (names
may vary; semantics may not):

1. `bind_reservation_in_uow(uow, *, key, reservation_id, recorded_at)`
2. `bind_route_in_uow(uow, *, key, route_authorization_id, budget_reservation_id, issued_at)`
3. `bind_receipt_in_uow(uow, *, route_authorization_id, receipt_id, decision_code, occurred_at)`
4. `remove_route_source_in_uow(uow, *, route_authorization_id)` for the
   verified unsent/released case; settled-route semantics remain blocked by the
   design question above.
5. A bounded `pending_for_recovery_in_uow`/equivalent query that returns exact
   operation keys and source references, not DTO rows.

Each bind must verify the real source row inside the same transaction; none may
accept an unattested ID from a later observer. `select_in_uow` must distinguish
three states: verified exhaustive empty -> `None`; verified selected evidence ->
`SearchStatusEvidence`; incomplete coverage/corruption/dangling expected source
-> typed `SearchStatusSourceUnavailable`.

## Scratch-test source recipe (facts, not generated DTO fixtures)

The existing production-shaped scratch DB/UoW fixtures are
`tests/fixtures/provider_routes.py:24-62`: they migrate a private SQLCipher file
to head and provide the real `AsyncUnitOfWorkFactory`. Real price/review/evidence
fixtures are at `tests/fixtures/budget.py:11-145,163-165`.

The reusable construction pattern is already demonstrated by
`tests/integration/search/test_search_receipts.py:85-207`: actual
`BudgetGuard.reserve` -> `SqlSearchRouteAuthorizations.persist_issued_in_uow` and
consume -> `ProviderCallRepository.finish` -> `BudgetGuard.settle`, followed by
the real receipt store at `:210-218`. The new persistence test should use that
chain (with locally selectable household/turn/route IDs), not the in-memory `Db`
double in `test_search_route_persistence.py`.

Concrete cases:

- Create two real routes with equal `issued_at` and controlled UUID bytes; settle
  in reverse order and prove issue-time/UUID-byte selection.
- Create a later real settled route without calling the receipt writer; select it
  with nullable legacy validation evidence and do not inherit the older receipt.
- Create a valid receipt chain, then in the scratch transaction delete only its
  route key to create an orphan; corrupt only canonical route storage for the
  malformed case. Both must fail installation, not disappear.
- Inject installation failure before the coverage marker and roll back; restart
  must repeat the exhaustive scan. A missing marker after the new schema exists
  is unavailable/damage, never verified empty.
- Build two real household chains and prove selection, sequence and latest
  pointer predicates cannot cross household boundaries.

## Genuine major authority dependency

Gate B is not needed to create the schema, install/verify legacy route and
SearchReceipt candidates, allocate sequences, perform CAS transitions, or
couple reservation/route/receipt/release writers.

Gate B **is required** for the Task 3 restart obligation that terminalizes an
admitted operation interrupted before any mode decision. The only existing
generic producer, `AsyncAuditLedger.append`, appends to the caller UoW
(`services/audit/ledger.py:272-289`), but the current audit receipt/draft has no
authenticated household/operation lineage. The unapproved proposal explicitly
chooses among household lineage, legacy adoption, signed version metadata, and
retention/deletion/backup behavior
(`.superpowers/sdd/owner-audit-lineage-decision-proposal.md:3-30,77-102`; SHA-256
`8cad27afc34a65f81d30990776a6ea378e85e06ae1589be4a285b09f23c3e67a`).

Therefore Task 3 may detect and keep such a row nonterminal/readiness-blocking,
and may reconcile its real budget/source state, but it may not fabricate
`search.mode.decided`, create an audit-only sidecar, bind a legacy event to the
current household, or publish a permanently incomplete terminal substitute.
Actual minimized `failed/interrupted` audit production, exact replay verification
and terminal pointer update remain blocked on approved Gate B plus Task 4. Full
Task 3 restart acceptance and any claim of Task 3 closure must remain blocked
until that contract exists.

## Implementation authority summary

- **Migration parent:** current accepted working-tree source head is
  `0022_owner_approval_evidence` (SHA-256
  `9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d`),
  over `0021_child_memory_locators`. `0014` is merely the last Git-tracked head.
  The accepted `0022` source remains uncommitted/undeployed. Immediately before
  future Task 3 migration authorship, obtain sole migration ownership and
  revalidate the entire graph; use `0022` only if it is still the sole head.
- **Minor internal scope additions:** the five producer/startup paths listed in
  the Result section and the source-coupling repository methods above.
- **Major blocker:** Gate B/Task 4 for authenticated pre-decision interruption
  terminalization. No narrow Task 3 implementation may select that policy.
