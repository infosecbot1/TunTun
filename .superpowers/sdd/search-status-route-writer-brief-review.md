# Route writer implementation brief — independent source consistency review

2026-09-23. SOURCE ONLY. Reviewed the full unreleased brief at SHA-256
`5cf4c704ef27396f77492f340d50caf30ada0a66fbd635f78b085c5246ddc80d`.
This is a specification/consistency review, not code, runtime, release, or full
workflow acceptance. Counts: **Critical 0 / Important 1 / Minor 0**.

## I1 — Explicitly capture first route issuance after acknowledged reservation

Brief lines 99–103 require genuine admission/source-time checks, and lines 126–131
require construction after an allowed reservation. They do not explicitly correct
the existing policy's earlier timestamp capture. In
`apps/core/src/tuntun_core/services/search/mode_policy.py:147`, `now` is captured
before consent/review and before the reservation await at 192–202; route
construction at 248–249 uses that same value for `issued_at` and expiry. The real
budget preparation captures its own later `created_at` at
`apps/core/src/tuntun_core/services/budget/guard.py:493–514`. The mandatory genuine
accounting verifier at `apps/core/src/tuntun_core/services/search/receipts.py:368–369`
rejects unless `reservation.created_at <= route.issued_at <= now`.

Consequently preserving that existing policy construction while implementing the
brief's correct source verifier rejects an otherwise genuine first route whenever
the clock advances between those captures. A fixed-clock integration fixture can
hide it. This is a necessary concrete caller correction within the seven-file
scope, not grounds to relax accounting verification or change the adopted policy.

**Required narrow correction:** after the genuine allowed reservation has been
acknowledged and its result/binding validated, capture `route_issued_at` once with
the existing trusted `_decision_time()` immediately before the once-only route
construction. Set `issued_at=route_issued_at` and
`expires_at=route_issued_at + timedelta(seconds=30)`, then seal those complete
canonical bytes. Keep the earlier consent/provider/citation decision snapshot
unchanged; no re-review, repricing, automatic retry, or replacement timestamps on
continuation. Add a genuine policy+budget+route adapter case where the clock
advances between policy entry and reservation creation, proving a valid first
bind and unchanged sealed issuance/expiry on same-token rollback continuation.
Retain rejection of source-time inversion, future issuance, and live expiry.

Root independently confirmed this source interaction while the review remained
frozen and requested the same bounded correction. No brief edit was made here.

## Material consistency checks with no additional finding

- The callable and sealed-input contract is present by explicit incorporation of
  the complete adopted report: brief 53–78 and 105–122 match route adjudication
  27–60 and retry preparation 86–154. This retains actual same-task DECIDING/no-plan
  ownership, latest authentic completed acknowledgment, exact r/r+1 cursor,
  same-token rollback retry, full canonical equality before UoW/before INSERT,
  and post-read exact committed-permit revalidation. The current bridge's
  reservation precedent is `status_writes.py:494–576` and actual handoff gating is
  `operation_handoff.py:146–164,187–224,276–294`; route behavior is still proposed.
- Brief 82–122 preserves claim-before-source, require_claim at inner bind,
  source/index/current atomicity, exact original commit plus complete exit,
  primary-error preservation, and same-original/same-task close recovery. It
  closes the actual equality early return at `route_authorization.py:1505–1518`
  and unbound adapter shell at `bootstrap/container.py:1715–1720`. Pure committed
  verification cannot repair missing source/index or refresh current policy.
- Typed `BudgetReservation` and the closed `SearchDenied("search_budget_denied")`
  branch are narrow internal safety choices consistent with source-writer report
  29–44,104–108 and its root adjudication 19–29. The actual contract at
  `packages/contracts/src/tuntun_contracts/budget.py:97–131` already distinguishes
  both allowed outcomes and all three denied outcomes, including intentionally
  absent quote fields. `SearchBudgetService.reserve_one_call` already returns that
  type with mandatory owner arguments (`consent_budget.py:78–117`). Current
  `mode_policy.py:203–220` instead admits loose objects and releases an ID from a
  mismatching result. Removing that behavior follows the genuine-result boundary;
  it neither invents budget policy nor grants new release authority.
- The existing `SearchDenied` class and outer fail-closed handler are concrete
  (`mode_policy.py:21–22`; `workflow.py:885–886`). Brief 133–138 expressly denies
  Gate B audit/terminal proof. Its retained later workflow obligations prevent
  this narrow denial branch from being counted as completed no_web lifecycle.
- Brief 140–149 matches adjudication 71–86: only exact completed route rollback
  and still-active deciding ownership may select abandonment, followed by genuine
  independent source proof. Current `_release_unsent_locked` checks allowed,
  reserved and authentic not-sent source conditions (`guard.py:1449–1502`), and
  `_release_proven_unsent` samples its own clock at 1504–1510. The old supplied
  proof timestamp alone is not evidence of a persisted release-time bug.
  Released accounting cannot satisfy route INSERT's exact reserved requirement
  (`route_authorization.py:711–730`), while the status reserved phase requires
  allowed accounting rather than literal reserved financial state
  (`search_status_repository.py:1241–1247`).
- No disguised completion or unauthorized policy expansion was found. Brief
  3–6,21–25,35–40,172–187 explicitly retains incomplete production composition,
  genuine shared bridge wiring, start/lifecycle/receipt integration and later
  objective gates. It preserves the sole predecessor0022 kernel exception
  (167–170), required caller inventory/migration, and all holds. These are bounded
  increment obligations, not exemption from the adopted complete source-writer
  caller migration or eventual full production proof.

## Evidence identity and limits

Fully read the requested brief, route retry adjudication and preparation report,
source-writer interface report sections 1/3/4/5, and its root adjudication; checked
the relevant blueprint sections 4/6/10 and actual source anchors cited above.
The requested using-superpowers skill exempts dispatched subagents; the receiving
and requesting review skills supplied the verify-against-source/severity rubric.
No children were created. No Python/SQL execution, imports, collection, statics,
Git, installs, external/device/credential operations, cleanup, or production/test
edits occurred. The sole write is this report. Existing budget source may still
change; these source observations do not accept its current implementation.

Controlling document hashes:

```text
route-writer brief           5cf4c704ef27396f77492f340d50caf30ada0a66fbd635f78b085c5246ddc80d
route-retry adjudication     f13d216f6a2368e13d5dcc8822b81636a88873b267533a27ce0d945b4790f954
route-retry preparation      96cae5189ff84f23fde77769722b37fbce30e9a6b4d2498f7f979084febe719b
source-writer report         ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1
source-writer adjudication   89554365a6650f07bda4007b921695a9b4c78b0ca08fd543843189ef8051519b
mode_policy.py               097c85d285e61d8479b4ff562b022ca4499dafb62536d2f2b1fb0e03ea5ef4c2
receipts.py                  68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
guard.py observed            b6842ee541bac0d708f0014c84e6fa8c27beb3abb22f5847f388d298a273a4ea
```

Disposition: correct I1 before releasing the route group; no other material
brief correction recommended. Runtime remains exclusively with the separately
authorized budget writer. This review provides no permission to run the route
draft or bypass its fresh-hash release and later acceptance gates.
