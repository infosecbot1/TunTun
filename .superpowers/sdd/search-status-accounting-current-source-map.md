# Search status accounting — current source map

2026-09-23. SOURCE-ONLY readiness audit. Root retains sole runtime ownership.
Only shell source reads/searches/hashes and this report write were performed;
no Python, import, SQL execution, tests, collection, lint/type checks, Node,
network, Git mutation, installed database, credentials, or provider activity.
All paths below are relative to this worktree. Production locations beginning
`services/` mean `apps/core/src/tuntun_core/services/`.

## Result and authority

The required verifier functions and frozen result types do not yet exist in
current production source. The success proof is reusable, and the recently
accepted BudgetGuard terminal reader now supplies the conservative non-success
proof the older preflight described as missing. It does not directly satisfy
the blueprint signature, output, route linkage, or exhaustive call checks.
Denied and zero-call released rows require explicit additional branches.

Inputs read: accepted `search-status-task3-repository-blueprint.md` sections
3–4 and 6, and all of `search-status-task3-persistence-preflight.md`. The latter
is historical context: its settled-route deletion warning and old line numbers
are superseded by current source and root's accepted cleanup/revocation work.
This audit does not reopen that policy or assign changes to those writers.

Required public boundary, unchanged from blueprint:

```python
verify_search_accounting_in_uow(
    uow, *, reservation_id: UUID, household_id: UUID, turn_id: UUID,
    route: SearchRouteAuthorization | None, budget_evidence, now: datetime,
) -> VerifiedSearchAccounting

verify_persisted_search_receipt_in_uow(
    uow, *, route: SearchRouteAuthorization, budget_evidence, now: datetime,
) -> VerifiedSearchReceipt | None
```

These must be synchronous reads over the supplied `UnitOfWorkProtocol`, not
async store operations opening their own transaction. The existing protocol
already exposes `exec_driver_sql`; async owners can call the verifier using
`run_sync` (`services/transactions/protocols.py:13–38`). No new SQL repository
facade API is required for this slice.

## Proven reusable seams and gaps

| Source fact | Exact reuse and missing proof |
| --- | --- |
| `services/search/receipts.py:299–432`, `_require_terminal_settlement(db, route, budget_evidence, now)`, reads one reservation, all reservation-bound calls, and all reservation-bound ledger rows. It requires succeeded/finished, route request/attempt/provider/model/pricing and request commitment equality, authentic usage/pricing, canonical usage/receipt copies, charge recomputation, price/FX/policy equality, ledger estimate-overrun and settlement time equality. | Extract the successful accounting core; preserve the success-only wrapper for SearchReceipt creation and reopening. Current `_TerminalSettlement` at :115–119 returns only ledger ID, charge, settlement time. It omits call ID, reservation created time, parsed call finished time, states and reserved amount required by `VerifiedSearchAccounting`. |
| `services/budget/guard.py:715–856`, `require_settlement_in_transaction(self, db, request)`, now reopens settled rows read-only. It validates succeeded/failed/cancelled/ambiguous calls, authenticated snapshot, settlement/reconciliation/ledger times, ledger month/reserved amount, price/FX/policy fields, conservative/overrun/hard-cap flags and expected charge/usage/receipt fields. | This is the current replacement for the blueprint's old `_settle_locked` reference. Actual writer is now `settle_in_transaction` at :438–650. Extract its read-only comparison core with an explicit evidence dependency; do not invoke the writer from an observer. Current return is `BudgetSettlement`, omitting ledger/call IDs and source times, and the signature requires a configured guard although the blueprint supplies only `budget_evidence`. |
| Guard terminal reader queries calls by reservation **and attempt** (:728–735); receipt reader queries only reservation (:333–340). Guard checks call-to-reservation equality but not route authorization, household/turn, web-search purpose, request commitment or redaction-null shape. | Status verification must gather all implicated rows before checking equality. Do not hide an extra wrong-attempt call using the guard predicate. Route-specific candidate coverage can use the existing OR search pattern in `route_authorization.py:757–774` (authorization OR reservation OR attempt). No broad table join that filters damage away. |
| Guard reader uses `int(...)`/`str(...)` coercions (:770–783), and merely checks that call `finished_at` is non-null (:760). Receipt reader's integer/string primitives are exact (:445–462), but only checks `finished_at` is a string (:360). | The status boundary additionally needs exact non-nil canonical IDs, exact primitive/bool-flag shapes, bounded amounts, canonical source timestamps, and no future source times. Parse created/started/finished/settled/reconciled fields, rather than exporting unchecked strings. `services/storage_time.py:12–21` is the reusable canonical UTC parser. |
| Receipt success core does not compare ledger month/reserved amount, reservation overrun/reconciled time, or hard-cap flag shape. Guard terminal core already compares those (:784–804, :837–847). | Preserve the union of the two existing proofs; extracting just one weaker half is insufficient. Validate recorded hard-cap as 0/1, not against a newly calculated monthly total. |
| `services/budget/evidence.py:146–216` authenticates a canonical pricing snapshot against key/HMAC and duplicated quote, request/attempt/usage-ceiling fields. `:298–391` authenticates canonical provider usage and call/reservation linkage. `:36–53` parses canonical bounded usage ceilings. | Reuse these proofs. The pricing verifier samples its own evidence-service clock for FX effective-date sanity (:172–176); it does not accept `now`. The new boundary must still enforce its explicit source-time `now` checks. No stale-price catalog lookup or current provider-review dependency is needed. |
| `services/search/route_authorization.py:643–658` exposes the canonical route parser. `SqlSearchRouteAuthorizations.require_issued_in_uow` at :1540–1554 opens an exact key but returns only the parsed contract. | A supplied contract object is not proof of persisted identity. Reopen exact canonical `search.route.authorization.<route ID>`, parse and compare the whole contract; inventory additionally compares every actual key to the full canonical key. Merely parsing a UUID suffix is insufficient. |
| `BudgetTurnBindingV1` at `services/budget/guard.py:60–64` contains household/turn/request/attempt; reserve writes it atomically at :213–226 as `budget.turn.<reservation ID>`. | Canonically parse the real binding and compare all four IDs with reservation, verifier inputs and route when present. This is a plain transactional binding, not newly authenticated household audit lineage. Owner budget reader's `_budget_scope` shows canonical parsing at `adapters/sqlcipher/owner_provider_budget_views.py:657–731`, but scans all reservations and assumes one household. Do not reuse that whole reader for selected multi-household source verification. |

## State-by-state source requirements

All cases first prove the exact reservation/budget.turn binding, category
`web_search`, canonical usage ceiling (one web-search call), exact amount bounds,
canonical times, closed outcome/state/transport vocabulary and route equality
when a route exists. A route-less input is not permission to ignore a surviving
call's inconsistent identity. The repository owns whether a route absence was
legitimate removal versus a missing bound source.

| Real state | Current source recipe and verifier behavior |
| --- | --- |
| Settled succeeded, with or without SearchReceipt | Use the extracted receipt success proof plus the stronger recorded-field checks above. Exactly one finished call and ledger; authenticate real provider usage and pricing; derive actual charge. Missing SearchReceipt must not invalidate money proof or invent citation outcome. |
| Settled failed/cancelled/ambiguous | Use the guard reader's separate branch at :827–847. Exactly one matching finished call, all three call usage-receipt columns null, authentic pricing, charge = original reserved amount, ledger usage literal `null`, all ledger provider-receipt fields and accounting basis null, conservative flag 1, both overrun flags consistent, ledger price/FX/policy/month/reserved/time equal reservation, reconciled time = settled time. No usage receipt or zero charge may be synthesized. |
| Reserved/not_claimed | Authentic snapshot and bounded reserved amount, no call/ledger/charged/settled/reconciled state. Real route consumption atomically creates call plus claim phase (`route_authorization.py:1645–1689`), so zero calls cannot substantiate a claim/sent phase. A route may not yet exist. |
| Reserved/claim_begun | Exactly one bound started/claim_begun call, no finish or usage triplet; no ledger/charge/settlement. With route retained, the existing consumption-marker and route-call shape helpers at `route_authorization.py:745–845` are read-only source examples. Do not call the release helper merely to verify. |
| Sent/marked_sent or sent/network_invocation_starting | Exactly one bound started call at identical phase, no finish or usage triplet; authentic original reserved amount remains outstanding. Source pair writers are `guard.py:313–358` and `services/providers/call_repository.py:136–168`. |
| Sent/finished but unsettled | Exactly one finished succeeded/failed/cancelled/ambiguous call, no ledger/charged/settled/reconciled fields. Successful usage needs its authentic triplet; non-success needs all three null. `ProviderCallRepository.finish` at :170–291 leaves reservation state sent and phase finished. Keep reserved amount outstanding until actual reconciliation; expiration or a finished call does not itself release it. |
| Released/finished with one call | Guard `require_released_in_transaction` at :858–918 proves one cancelled/finished call, finish = reconciliation time, no charge/settlement/ledger, matching fields, no usage triplet and authenticated snapshot. Add route/turn/household proof and exhaustive call selection. |
| Released/finished with zero calls | Genuine case: `_release_unsent_locked` permits not_claimed/no-call at `guard.py:954–965`; route classification explicitly accepts no calls/no markers for already released at `route_authorization.py:857–859`. Guard's public released reader rejects it because :892 requires exactly one call. New verifier needs a separate genuine zero-call release branch: authentic reservation, finished/reconciled, no charge/settlement/ledger, no contradictory call. A release does not create a provider_call_id. |
| Denied | Writer `guard.py:138–175` makes a real denied/not_claimed row with reserved 0, no charge, and exact denial outcome. Require no calls/ledger and no terminal/reconciliation times. Unknown-price **and cloud-egress-frozen** deliberately omit the entire pricing/policy/key/HMAC group; neither should invent a snapshot. Hard-limit denial retains the actual signed quote even though reserved is zero. |

### Concrete denial mismatch needing a narrow evidence seam

`deny_hard_limit` retains `snapshot` (`guard.py:149–175`) and stores reserved=0
(:194–205), but `BudgetEvidenceService.require_pricing_snapshot` requires
`quote.amount_micros_sgd == reservation['reserved_micros_sgd']` (:205). An
authentic positive-price hard-limit denial therefore fails this method as-is.
This is a signature/data mismatch, not evidence that the writer fabricated a
row. Unknown-price/frozen denial has a different intentional null shape.

Proposed implementation decision: extract the common authenticated snapshot
parsing/comparison into an internal evidence helper and add a narrowly named
denied-pricing verifier for an exact denied/deny_hard_limit/zero-reserved row.
It validates the authenticated quoted amount separately (including bounds and
usage-based amount consistency) while preserving every other binding check.
Keep the existing allowed-reservation verifier's amount equality unchanged.
Do not pass a modified fake reservation mapping to the existing method and
describe that as verification of the persisted row; do not introduce a generic
`skip_amount_check` switch.

## Authentic SearchReceipt reopening

`ControlledSearchReceiptStore.load_for_turn` (`receipts.py:155–162`) opens a
separate UoW and only parses. It cannot be the required public caller-UoW
verifier. Canonical parse helper already exists at :507–522. `_build_receipt`
(:199–259) is the authoritative persisted shape:

- Exact single route/reservation/ledger tuples, matching turn, controlled mode,
  pass_count=1, provider and recorded provider-review version.
- ID `uuid5(route.route_authorization_id, 'tuntun.search-receipt.v1')`, exact
  route request commitment, actual_cost_micro_sgd = verified charge, and
  occurred_at = verified settlement time (not insertion or answer completion).
- Two accepted decisions only. Answered requires positive source/citation
  counts, citations <= sources <= route.source_cap; no-accepted-public-sources
  requires both counts zero. Contract alone is weaker: `decision_code` is an
  arbitrary bounded string and its validator only enforces pass/tuple lengths
  and coarse caps (`packages/contracts/src/tuntun_contracts/search.py:279–315`).

Reopen the persisted route and successful settlement, then select and parse
the exact turn-key receipt and compare all the above. A missing receipt returns
None only after authentic accounting/source proof. A malformed, mismatched or
unsupported multi-pass receipt is failure, not absence. Inventory must validate
actual candidate key against canonical parsed turn key; the exact-key selected
reader cannot discover an unrelated malformed alias by itself. That exhaustive
coverage obligation remains with the status repository installation owner.

Result/source-set commitments authenticate content at creation, but their
underlying transient excerpts, answer and first-pass payload are not retained
for recomputation. The required function receives budget evidence, not the
search commitment root. Do not promise that reopening revalidates those private
content HMACs or refetches citations. It verifies canonical persisted receipt
shape and the complete genuine retained financial/source chain. Returned
`VerifiedSearchReceipt` contains only IDs, outcome and settlement-derived time;
it must not export commitments, counts, provider payloads, costs or SQL rows.

## Smallest implementation ownership proposal

These are proposed boundaries, not edits performed or additional authorization.

1. `services/search/receipts.py`: own both required public synchronous functions,
   frozen/slotted `VerifiedSearchAccounting` and `VerifiedSearchReceipt`, shared
   exact source primitives, route/budget.turn reopening and state dispatch.
   Keep `_require_terminal_settlement` as a success-only compatibility wrapper
   over shared verified success proof so existing receipt creation stays strict.
   Accounting result uses optional call/ledger IDs and optional finished/settled
   times for genuinely absent sources, source reservation/transport/call states,
   created time, transient original reserved and optional charged amounts.
   Exact names of these internal fields are not fixed by the blueprint prose;
   root should freeze them before repository consumption. No status-table costs.
2. `services/budget/guard.py`: if sharing the accepted terminal comparison core,
   own only the narrow extraction from `require_settlement_in_transaction` into
   an explicit-evidence read-only helper and delegate the existing public guard
   reader to it without changing its caller contract. Preserve existing release
   reader's call-owner contract; status adds the zero-call branch separately.
   Do not change reserve, settlement mutation, reconciliation, release, cleanup
   or revocation behavior in this slice. Search route-specific checks remain in
   receipts, not a new generic evidence framework/cache.
3. `services/budget/evidence.py`: own only denied hard-limit snapshot proof and
   its shared authenticated extraction; existing pricing/usage callers retain
   their strict behavior. Its protocol addition belongs next to `_BudgetEvidence`
   in receipts. If root chooses a different proof seam, it must solve the actual
   positive-quote/zero-reserved case explicitly.
4. A new `tests/integration/search/test_search_accounting_verification.py`: own
   direct verifier tests against genuine synthetic writer chains for each state
   above, historical reopen, corruption/extra-row cases, exact result shapes and
   read-only caller transaction behavior. Add limited tests to existing
   `tests/integration/search/test_search_receipts.py` only if needed to prove the
   success-only writer wrapper still rejects non-success and preserves replay.
   Any shared budget helper extraction also needs its existing budget regression
   coverage; root alone decides/runs the commands.

Existing real fixture chain is at
`tests/integration/search/test_search_receipts.py:93–220`: actual reserve ->
persist/consume -> mark sent/network starting -> authentic usage/finish ->
settle. Existing real receipt cases are at :274, :318, :446, :514, :555 and :597.
Reuse the synthetic source recipe, not fake settled SQL inserts or an unrelated
in-memory Db. This audit did not read, collect, modify or run the future status
persistence suite. Source-verifier test ownership must remain separate from
schema/CAS/coverage/recovery tests.

Typed error ownership still needs one shared location: production currently
has no `SearchStatusSourceUnavailable`. Avoid a receipts -> SQL status repository
dependency just to import it. Root should freeze a small shared error location
or an explicit closed source-error translation at the repository boundary;
unsupported contracts, missing sources and invalid accounting cannot become
None or raw exception strings. This is an integration naming/dependency choice,
not an unresolved financial policy.

Out of scope: SQL status repository/migration/index mutations, ownership permits,
producer wiring, audit Gate B, bootstrap recovery, profile/search cleanup,
revocation accounting and transport writers. A later binder compares pending
context_session_id to route.session_id; neither verifier signature contains
that pending context, so this remains a repository-bind precondition.

## Invariants confirmed for the proposed slice

- No historical monthly-total or current-limit reevaluation. Guard writer
  computes hard cap at settlement (:556–571), but its reader only validates the
  recorded flag and fields. `services/budget/accounting.py:74–109` is a monthly
  aggregate reader, not an individual source-authentication substitute.
- No old consent-row existence/currentness, current consent generation, current
  subject/provider review, or route-expiry requirement when reading history.
  Do not call `SqlSearchRouteAuthoritativePrerequisites` (:1270 onward) or
  `consume_for_adapter_in_uow` (:1581 onward) from history verification.
- No broadened receipt creation/reopening: succeeded remains mandatory even
  though general accounting accepts authentic conservative non-success money.
- No cleanup or revocation policy changes and no new audit-lineage claim.

## Read baseline hashes

SHA-256 values captured from source during this audit:

```text
f28f84476691bf6532d0ceb8d93d184770e83e19adab3c9984b8c5303d058a81  services/search/receipts.py
1168fa5bb17b0a49d98074677dfe14b683719a8ea078784ace7c9fbffe8a9526  services/search/route_authorization.py
0e7e5e9701a73365f1241e33c285c79fc87f5405a75d63474fe4fed2bcdd48b5  services/budget/guard.py
cc0883df876d446298c5aaab8494e47b455575be4af236d2a5145324a320dcae  services/budget/evidence.py
b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10  .superpowers/sdd/search-status-task3-repository-blueprint.md
dfe2fea8adf2b6cf4b27c13c4839cc9c02a6ba97b6a2f64b06f650bd45d64dc7  .superpowers/sdd/search-status-task3-persistence-preflight.md
```
