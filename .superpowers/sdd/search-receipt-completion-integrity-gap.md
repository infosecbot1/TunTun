# Receipt completion: verified persisted-proof gap

2026-09-23. Investigation evidence and decision request, not an adopted storage
design, production edit, or completion claim. Full Phase 1 remains ACTIVE.

## Why the next action changed

The preceding ETA reply was status-only and made no implementation progress.
Root revalidated the actual linked worktree at HEAD
`f779ee813929fdcf142d4adc681d2704c83f3a09` (56e717). During complete handoff and
positive-test plan review, the fault preparer identified an exact signed-source
proof that the proposed repository reuse cannot supply. Independent source
tracing and a real scratch-database diagnostic confirmed it. This turn is
PROGRESS because that evidence changes the implementation boundary; the plan
fragments by themselves are not implementation progress.

The adopted completion design requires reopening exact signed receipt proof,
rejecting tampered receipts, and proving completed A before same-household B.
The existing blueprint section 4 rule 7 specifies structural and financial
verification. Those checks are real and implemented, but do not authenticate
every byte of a persisted SearchReceipt. Do not conflate the two guarantees or
silently drop the stronger adopted completion tests.

## Source evidence

All production paths below are under `apps/core/src/tuntun_core/`.

- `services/search/receipts.py:171–241`: the persisted verifier checks canonical
  parsing, deterministic receipt ID, source tuples, request commitment,
  provider/review, amounts/times, outcome and count shape. It does not recompute
  the source-set or result commitments.
- `adapters/sqlcipher/search_status_repository.py:1527–1637`: `_receipt` and
  `_prove` add binding/state checks, not a saved-byte authenticity check.
- `services/search/receipts.py:1037–1057,1174–1202,1258–1322`: genuine production
  and committed replay rebuild the receipt from the private sealed draft and
  compare its canonical bytes. The original commitment preimages include
  transient excerpts, answer and first-pass response commitment. Supplying a
  signing key alone cannot reconstruct those absent historical preimages.
- `services/search/status_writes.py`: `_SourceIds`, `_Candidate` and `_Cursor`
  contain source identifiers but no signed-byte witness. Cleanup/finish tokens
  lack the original receipt preparation. Completion acknowledgement clears the
  old cursor/token/ack; `_begin` replaces the retired slot. Consequently a live
  digest alone would not authenticate A after completion and before B's start.
- `tests/integration/search/test_search_status_receipt_integrity.py:100–146`
  deliberately flips exactly one 32-byte commitment value, preserves canonical
  form and all financial/ID/count predicates, and asserts that the general
  verifier still accepts it. Its later genuine committed-store continuation
  rejects the change using the private signing preparation.

Root inspected these actual sources in 2ffd91, d78654, 7ac50d, 4e7788 and
5a879e. Source-only independent investigation by
`receipt_completion_handoff_plan` reached the same conclusion. This is not a
claim that provider accounting verification or genuine receipt replay failed.

## Executed diagnostic

Root was and remains the sole Python/SQL/test/static owner. Command in the
existing qualified worktree and venv:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_status_receipt_integrity.py -k 'source_set_hmac or result_hmac' --tb=short
```

Launch 0c085c / session29917; terminal 1dd240, exit0: **4 passed, 8 deselected,
1 existing LangChain warning, 7.13 seconds**. The four cases cover both genuine
receipt outcomes and both changed commitment fields. Their passing assertions
confirm the structural-verifier limitation AND the original store's proper
rejection. They are diagnostic evidence, not four passing completion tests,
not a new whole-module/full-suite gate and not a repaired vulnerability claim.
No handle remains live. No production or test source was modified.

Full final answer-wave 56-entry manifest check 43add3: ALL OK. Its prior
334-pass bounded acceptance and 30+2 wider lifecycle failures are unchanged.

## Alternatives and scope boundary

1. **Recommended direction, approval required:** add durable authentication
   metadata for the complete minimized receipt, bound to its exact identity
   and source context and produced atomically with the genuine receipt. This
   needs no saved answer/excerpt text. It can permit later cleanup, subsequent
   admission and restart reads to authenticate the saved bytes. It requires an
   explicit version/source contract, verification-key composition, old-record
   handling, startup coverage and deletion/export/backup integration. Existing
   unsigned records must not be silently re-signed as if authentic. The precise
   format and migration design are not approved by this report.
2. A private digest carried through the live receipt cursor is a bounded
   implementation amendment for live cleanup, but is insufficient after slot
   retirement, across household turnover or restart. Retaining a predecessor
   witness would change the accepted clearing/history rule and still would not
   solve arbitrary historical records. Do not substitute this narrower end
   state for the full requirement.
3. Reusing the present structural/financial verifier would satisfy its old
   documented contract but not the stronger signed-byte tamper tests. Do not
   label it full receipt authenticity or waive those tests merely for green.

Existing primitives make option 1 technically plausible: source inspection of
`services/identity/runtime.py:44–136,262–305` found configured receipt-key slots
and `HmacReceiptSigner`; bootstrap already composes other authenticated receipt
services with that key material. Controlled-search composition takes an
explicit root/key ID. This is source feasibility only: no Keychain, real key,
installed database, native capture, external service, VPN or robot was touched.
The current key interface exposes current material, not a historical key
registry; no new rotation or recovery policy is implicitly approved.

Follow-up source feasibility (root c71a81): the existing
`services/actions/receipts.py:74–116` authenticates an entire canonical action
receipt with a purpose-separated commitment. It is a relevant pattern, not a
search implementation. Installed composition reads configured identity keys
at `bootstrap/installed_live_cloud_production.py:236`; the search-status
repository is presently constructed before `task1_keys` are loaded in
`bootstrap/container.py:2585–2590`. A required search authenticator therefore
also needs intentional construction-order wiring, not worker-side credential
lookup. The independent feasibility report identifies exact profile search
discovery/deletion, legacy installation, managed backup and key-ID restoration
as required qualification surfaces. None was changed or runtime-verified here.

The user authorized small design changes, but this durable source/version and
legacy-record change is materially larger than the adopted four-file private
cleanup repair. Request approval for that direction before its design or
implementation is adopted. Unrelated major consent/identity decisions remain
unanswered. Do not mark the entire full goal blocked on this first occurrence;
independent work remains and no blocked audit passes.

## Returned planning artifacts

All three preparers are source-only; their proposed Python blocks have never
been executed or installed as production/tests. Root fully read the handoff
fragment and the constructor/positive-test fragment (including re-reading the
truncated middle region). The fault fragment remains only partially root-read
and must be read fully before integration. No assembled implementation plan or
production/test edit release exists yet.

```text
bc8fe8106a9456420c3a880e561f1d078c86b9fa1e31e69f3c46dbc4fc977e94  search-receipt-completion-handoff-plan-fragment.md
e6702beb2e087703e0974e430a9569695e19274d6a3d0c744600de290ec0adcb  search-receipt-completion-test-plan-fragment.md
5585b1af3af5486bf49c82fdc3896e525e7da7d2f0fdc739b06c9fdb01e33133  search-receipt-completion-fault-plan-fragment.md
```

Root matched these identities in 774d84. The proposed graph test's two missing
required dependencies, all eleven constructor sites and observing-factory
identity remain required. Fault-plan missing-symbol collection errors are not
behavioral RED; its test staging needs correction in the assembled plan.
Same-household B-before-exit/ack and public-observer fault integration also need
explicit complete coverage; the preparer's caveats are not acceptance waivers.

## Next action

Obtain the major durable-authentication direction, then resolve its complete
source/key/legacy contract before claiming the completion plan executable.
Preserve the current reviewed design bytes; record any adopted amendment
separately. Constructor preparation and other independent full-Phase-1 work
remain possible, but cannot be represented as this integrity repair completed.
All original full-scope obligations and Git/external/installed holds remain.
