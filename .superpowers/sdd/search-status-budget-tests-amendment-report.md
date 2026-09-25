# Sealed reservation budget tests — source-only amendment

2026-09-23. Bounded source preparation complete; ALL CASES UNEXECUTED.
No import, collection, Python/SQL/Node execution, formatter, type checker or
behavioral test run occurred. No RED/GREEN or accepted behavior is claimed.
Runtime remains with the designated writer; root must hand off this file before
that writer imports, collects, formats, edits or executes it.

## Exact artifacts and hashes

- Test: `tests/integration/search/test_search_status_budget_writes.py`
  SHA-256 `b08d1615e2a661b5c397c3cba3f2964ad828fb9508d55dde25707608d9fcf5ea`.
- Exact original before-image:
  `.superpowers/sdd/search-status-budget-tests-amendment-before.py`
  SHA-256 `fec7ca9923d55966ee7993636f3a5fcfc80c4a2a3c8f7f8043c51445024e7a0b`.
  Captured with apply_patch before editing; hash equals the supplied original.
- Full-context before/final test patch:
  `.superpowers/sdd/search-status-budget-tests-amendment-full.patch`
  SHA-256 `737e4b7f36a6578ea03ab2cbd62d4cd1195417fb1cd145a725c55daa2936fe0e`.

Read the full original root amendment, writer brief and earlier preparation
report, plus TDD skill and anti-patterns reference. Read the subsequently added
I1 read/result seam and updated writer requirements. Root amendment at final
inspection: `aa17f70b29469ea40edf13a4d18b627c3ae061a98c121a8f4664e011c4d56bad`;
writer brief then: `6670e85cd9c59869703840a8711d38eeb40033cdb9bc81a522f73706d8a2ca27`.
Only the test and new amendment-prefixed artifacts were edited, all via
apply_patch. Original preparation report and root briefs remain untouched.

## Source count and exact delta

22 test functions; 62 parameter-expanded cases, counted from source literals.
Original 15 functions/40 cases remain; seven functions add 22 cases.
No skip/xfail or collection result is used as evidence.

| Added function suffix | Cases | UNEXECUTED assertion |
| --- | ---: | --- |
| sealed_retry_rejects_independently_valid_changed_preparation | 5 | isolated changed creation, isolated expiry, signed rate, signed provenance/commitment with same amount, signed usage; alternate real source independently authenticates, baseline token rejects before opening write UoW |
| resume_rollback_decodes_sealed_input_and_reuses_authentic_attempt | 1 | exact retained token and rollback ack; pure codec/no clock or new preparation; distinct genuine original UoW; complete source-row equality |
| resume_committed_rebuilds_exact_result_without_writes_or_claims | 5 | allow, soft warning, hard denial, unknown-price denial, frozen denial; exact canonical result after live review/freeze drift; one actual exited read UoW and genuine committed lookup before/after it |
| resume_requires_current_deciding_body_and_unsuperseded_ack | 7 | foreign task, copied record and actual close from both resolved outcomes; genuine later committed refresh supersedes committed recovery |
| generic_bind_reservation_issuance_rejects_unsealed_input | 1 | generic event path cannot mint an unsealed reservation token or open a budget UoW |
| resume_rechecks_exact_committed_ack_after_read_exit | 2 | actual close or genuine same-task refresh after real read exit must prevent result delivery |
| committed_resume_rejects_changed_expiry_despite_authentic_signed_source | 1 | persisted expiry differs from sealed input while original signed pricing remains authentic; no repair or result |
| Added total | 22 | All UNEXECUTED |

Existing seven live-constraint retry cases now enter through the actual service
`_resume_reservation`; expiry, month, review, freeze and current-commitment
assertions remain. The original explicit manual same-token retry test remains.
Existing three exact-verifier cases retain their direct verifier assertions and
also invoke service recovery for intact, deleted-source and changed-binding data.
All original changed request/attempt/UUID/copied-token and foreign-owner negatives
remain. Issuance now uses `_prepared_reservation_input` and mandatory
`status_reservation`, checking exact retained bytes and the envelope bound.

## Authenticity, fixture corrections and review findings

The original genuine SQLCipher/UoW fixture is factored into `_database_at` with
its original setup/teardown intact. One second private isolated database supports
alternate-input validity proofs. Its actual tracker/body/bridge is newly created
with the same real admission identities; both databases use genuine kernels,
mandatory owned wrappers, authenticated finance and status repositories. This
does not inject source rows, candidates, signatures or positive outcomes. The
test never constructs or modifies unknown `_PreparedReservation` fields.

Actual guard preparation obtains alternate valid input via its existing expiry
configuration, real FakeClock and real catalog records. A one-second later
creation plus 899-second duration keeps absolute expiry fixed. The expiry-only
case leaves creation fixed. Signed provenance changes retain the amount while
changing authentic snapshot and HMAC. Both original and alternate real source
rows pass the actual evidence verifier; then the original authentic sealed permit
rejects the alternate before any new original UoW or source INSERT.

Source review found that the original `_assert_bound` used allow-only
`require_pricing_snapshot` for hard denials. Its positive quote cannot equal a
zero-reserved denial. The helper now calls existing genuine
`require_denied_hard_limit_pricing_snapshot` for this exact outcome and preserves
the commitment assertion, all source checks and accounting verification.

The existing bridge fences new mutations after rolled-back acknowledgment.
Tests do not invent supersession from that state: they use the required retry
path, and test later source-aware supersession from actual committed sources.

Negative tripwires forbid preparation/UUID/quote/signing and, for committed
recovery, reserve kernels/bind/retry/claim/ack/commit. The decoder runs genuinely
with clock access forbidden only during decoding; trusted live-time transaction
checks and signature verifiers remain untouched. Lookup and exit observers call
actual implementations and never alter transaction outcomes or supply authority.
Close cases use actual handoff `_request` and drain actual cleanup via `failed`
in finally; `_NoResources` still reports failure, never successful cleanup.

## Remaining mandatory work and exact prerequisites

The production writer must stage the adopted mandatory service/guard/port and
handoff callable boundaries, including I1 `_read_committed_search_reservation`,
then establish actual behavioral RED/GREEN with the runtime it owns. The codec
tripwire expects the brief's UUID preparation binding in
`consent_budget.uuid4`; if implementation legitimately centralizes UUID generation
elsewhere, relocate that negative tripwire to the actual generation seam without
weakening no-new-ID assertions. No further production API was invented here.

Still required, not represented as completed by these cases:

- Genuine cancellation/lost delivery during callback or commit; primary exception
  preservation across exit/ack failure; pre-entry/bind failure; unknown/incomplete
  original exit and original-task-only aclose recovery; never automatic retry.
- Unclaimed/pending/unknown attempt lookup, malformed/missing/empty/non-bytes/
  oversized envelopes, strict canonical codec field/type/size/version negatives,
  plan publication/answer-task ownership, cleanup owner, retirement and cleared
  retained references. These need actual bridge/financial boundary coverage.
- Close racing a claimed source write, interrupted read exit, cancellation during
  committed read, and genuine lost-delivery continuation (the new read-exit
  observers establish the post-read eligibility check only).
- Further represented-source tampering such as a newly signed changed stored
  price/usage/commitment under the same IDs. This draft proves valid alternate
  preparation rejection and changed persisted expiry, not every stored-field
  permutation or the full malformed-codec matrix.
- Runtime formatting/type corrections and the complete writer/bridge/budget/
  persistence gates, existing caller migrations and all subsequent integration
  obligations remain with the implementer. No whole-search or Phase1 claim.

Only read/search/hash/diff shell operations and apply_patch edits were used.
No production edits, external/installed/credential activity, Git writes, cleanup,
process discovery/kill or child agents were performed. Test source describing
future SQL/hooks/tasks is UNEXECUTED and does not consume or claim runtime.
