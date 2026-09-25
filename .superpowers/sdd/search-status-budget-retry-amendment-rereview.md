# Reservation retry amendment — I1 source re-review

2026-09-23. Bounded re-review of the amendment's new committed read/result seam
and corresponding implementation-brief additions only. The initial review
`2ff66f2681297b10c1f96200b48072ef05521773e73303db795c101201740866` is preserved.
No production/test edits, runtime, imports, collection, database/network access,
Git mutation or child agents. Repository mutation execution retains sole runtime.

## Verdicts

- **Contract consistency: PASS for the reviewed amendment, with I1 resolved.**
  The new seam completes the missing service-to-guard committed-read contract
  without introducing another owner or weakening original outcome semantics.
- **Implementation readiness: PASS at the bounded source-contract level.**
  The I1 dispatch hold is removed. This is readiness to implement the specified
  contract, not implementation acceptance or permission to take runtime. The
  existing repository acceptance, explicit runtime handoff and genuine-UoW gates
  still apply; this review grants none of them.

Open findings: **C0 / I0 / M0.** Initial I1 is closed; no new material conflict
was found within the changed section and corresponding brief additions.

## Resolution evidence

- Amendment `search-status-budget-retry-root-amendment.md:128–132` names
  `_read_committed_search_reservation` on the guard and requires it through
  `BudgetReservePort`. Its result is the ordinary `BudgetReservation`.
  The brief at `116–119` explicitly routes the service's committed branch through
  it, completing the absent factory/result boundary identified in I1.
- Amendment `135–143` requires the authentic committed permit and exact encoded
  input before opening the guard's existing read UoW. A single callback verifies
  status at the captured key/r+1/source/time, compares represented canonical input
  fields with sealed input, and reconstructs the authenticated stored result.
  Handoff/record stay outside that callback. This supplies both the missing
  baseline comparison and the result construction beside the existing finance
  dependencies, without exposing the factory or duplicating parsing in the service.
- Amendment `144–145` preserves legitimate omitted pricing for frozen/unknown
  denials. `147–155` requires the same committed permit/cursor after complete read
  exit, propagates cancellation/mismatch, and forbids reserve-kernel entry,
  write/claim/bind/ack, regenerated input and live-policy reclassification.
  The resolved original write acknowledgment remains the recovery authority;
  the new read does not create a replacement mutation outcome or retain an owner.
- Amendment `157–160` distinguishes the actual `DECIDING` handoff record from
  allowed/reserved and denied/deciding committed cursors. It does not reuse the
  empty-source issuance/rollback predicate. Brief `154–160` mirrors the read
  boundary, comparison, return and phase requirements.
- Amendment `186–189` adds explicit actual guard/port tests for allowed/denial
  result reconstruction, changed represented inputs despite genuine signatures,
  closure/supersession during the read, and stable historical outcomes despite
  current-policy drift. These are requirements, not executed results.

## Remaining evidence limits

The initial review's implementation obligations remain: strict lossless codec,
authentic financial revalidation, sealed issuance, reference lifetime/supersession,
same-task original-exit recovery and actual continuation/read-path tests. No
implementation or runtime behavior was re-reviewed or validated in this pass.
No whole-branch, production, Task3 or Phase1 readiness is claimed.

Reviewed document hashes:

```text
aa17f70b29469ea40edf13a4d18b627c3ae061a98c121a8f4664e011c4d56bad  search-status-budget-retry-root-amendment.md
08061f889b8c9d19932c50256a45ace5e9e7b835a43ebcd01a2acc38fc7fb0d4  search-status-budget-writer-implementation-brief.md
```
