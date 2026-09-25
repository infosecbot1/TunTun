# Post-timer remaining search failures: bounded source audit

2026-09-23. SOURCE ONLY. No production/test edits, Python/imports, SQL execution,
tests/statics, external access, Git writes or additional delegation. This report
is the sole file written. Existing timer acceptance334 and owned-route acceptance78
were not repeated or reopened.

## Finding

No independently actionable small repair was found that completes any of the
remaining failure families under the accepted semantics. The 15 recorded failures
split into **14 operations without a persisted receipt** and **one genuine
receipt-backed predecessor/replacement case**. The former require the already
pending Gate B audit-source contract; the latter requires the already identified
durable complete-receipt authentication contract. These are the same blockers,
not new major decisions inferred merely from missing implementation.

The baseline is `.superpowers/sdd/search-owned-route-root650-terminal.json`:
635 passed / 15 failed. `search-owned-route-root-verification.md` explicitly says
that this broader result precedes the later accepted two-case empty-receipt fix;
the fresh78 acceptance does not claim a full rerun. This audit makes no current
runtime-pass/fail claim.

## Actual non-receipt paths: 14 cases

| Family | Cases in the recorded failure list | Source cause |
| --- | --- | --- |
| Planned operation cancelled | composition first-pass commitment; pending-body/rejected-admission; repeated-cancel default/custom/eager; concurrent narrow/wide close (6) | Cleanup resources can finish, but the durable cursor has no terminal receipt/audit source. |
| Producer fenced or fails | producing-stage authority/mode/adapter (3); running-producer close; failure/external-close coalescing; same-binding duplicate after failure (3 more; 6 total) | Failure/cancellation occurs before receipt production. The missing terminal source makes cleanup coverage unproven. |
| Receipt call entered but not persisted | actual two-pass late_close=False/True (2) | Both variants seal the tracker before releasing the held receipt call. The call enters `ControlledSearchReceiptStore.record`, whose first action is `handoff.check`; this rejects the sealed turn or explicit close before any receipt write. |

Evidence:

- `operation_handoff.py:574-599` asks the bridge for successful finish readiness,
  finishes the body once, and obtains a completion permit only if that readiness
  is real. `_clean:831-837` converts absent completion into
  `search_status_pending_recovery` and sticky `CLEANUP_REQUEST_FAILED`.
- `status_writes.py:1650-1677` requires a terminal cursor, non-null terminal source,
  cleanup=false, and acknowledged current cause generation. Current owned route
  removal deliberately supplies none of these terminal/audit facts.
- `search_status_repository.py:1770-1782` accepts receipt-backed terminal states
  but rejects `no_web`/`interrupted`/`failed` because enforced-null audit slots
  cannot prove their approved terminal event.
- `test_search_operation_handoff.py:849-894` places the pause before the actual
  receipt store and seals before release; `receipts.py:1059-1067` performs the
  ownership/active check before parsing the sealed receipt or opening its writer.
  The name "receipt" on the pause is not evidence of a committed receipt.
- The call-order `_RouteLifecycle` at
  `test_controlled_search_workflow_composition.py:375-402` expressly supplies no
  durable cleanup proof. Replacing that observer with the real accepted route
  remover would not supply the missing terminal audit source.

The exception manifestations are secondary, not distinct new defects:
`operation_coverage_unproven` follows `_healthy` rejecting sticky cleanup failure
(`operation_lifetime.py:378-380`). The three repeated-cancellation cases correctly
preserve the caller's original cancellation while recording that failed cleanup.
The duplicate-failure case calls `begin -> _admitted -> require_active_turn`, so
the sticky coverage failure precedes its expected duplicate-latch error.

I considered moving duplicate rejection before tracker health to turn that one
assertion green. It would merely change the diagnostic while terminal proof
remains absent, and would violate the accepted ordering in
`2026-09-21-search-operation-handoff-design.md:45-55`: obtain the exact active
binding before rejecting that binding as already used. No such patch is proposed.

Exact blocker: approved authenticated audit-source metadata/lineage, including the
already pending independent store/ledger/pseudonym, legacy recovery/adoption and
signed metadata retention decisions. Once adopted, actual decision/failure/
interruption source production, close acknowledgement and completion remain
required implementation; resource cleanup or a disposition string cannot replace
them. Consent/identified-adult/face policy is not an additional dependency proved
by these 14 failing cases.

## Receipt-backed predecessor: one case

`test_old_direct_close_cannot_mutate_admitted_replacement_and_storage_is_bounded`
actually answers A, then requires genuine durable retirement before repeatedly
admitting B in the same household (`test_search_operation_handoff.py:554-617`).
`workflow.py:1341-1343` still discards the finish permit. Repository
`start_in_uow:367-402` still rejects an existing current row. These are concrete
missing seams, and the small internal design for repairing them is already
adopted in `search-receipt-completion-root-adjudication.md`.

However, `search-receipt-completion-integrity-gap.md` subsequently establishes
that the adopted stronger receipt proof cannot be supplied by current persisted
verification. This audit checked the current actual branch:

- `receipts.py:171-241` verifies receipt identity, source bindings, financial
  fields, outcome and counts but does not authenticate its saved source/result
  commitment bytes.
- `search_status_repository.py:1613-1630` delegates to that verifier.
- `test_search_status_receipt_integrity.py:100-146` explicitly flips one saved
  commitment while preserving its structural/financial shape and asserts that
  this general verifier accepts it; private sealed-draft replay then rejects it.
- The live bridge drops resolved receipt preparation and eventually clears its
  terminal slot. Its identifiers do not authenticate the saved predecessor bytes
  for B's later start, historical reads or restart.

Exact blocker: durable authentication for the complete minimized SearchReceipt,
with its explicit format/version, verification key composition/history, legacy
handling and lifecycle integration. Implementing only the unused completion
consumer with today's structural verifier would fail the accepted tamper proof.
Retaining a live digest would narrow the required A-to-B/restart semantics and
change the accepted history/clearing contract. Neither is a completed small repair.

The preparatory completion design and fragments remain useful after this decision;
no re-design of accepted owned route cleanup or timer behavior is indicated.
