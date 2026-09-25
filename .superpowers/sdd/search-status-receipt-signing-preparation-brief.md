# Receipt signing continuation tests — HELD source preparation

2026-09-23. Prepare one disjoint new test module under the already-adopted receipt
contract while B1 owns repository/validation tests and sole Python/SQL runtime.
This is source-only test preparation, not production implementation or RED/GREEN.

## Exact ownership and reads

Own NEW tests/integration/search/test_search_status_receipt_signing.py and named
preparation report/full-source new-file patch/manifest under .superpowers/sdd.
Verify target absent first. No other code/test/fixture/report edits. No imports,
collection, Python/SQL/test/static execution, children or runtime authority.

Read complete search-status-receipt-retry-root-adjudication.md, signing-amendment.md,
preparation-report.md and contract-review.md; names all share receipt-retry prefix.
Root has read their full adopted contract. Amendment replaces the old envelope
items: exact receipt-input-v1 full ordered draft/captured_now/verified call ID/
complete expected_receipt; no duplicated cost/time/key baseline or root in permit.
Use exact adopted store/handoff signatures, no additional production helper API.

Read actual receipts.py store/builder/shape/finance/parser, real bridge/handoff
issuance/ack/retry/actual task rules, original native transaction behavior and
every reused fixture helper. Tests/fixtures/search_status_owned.py plus real
owned budget/route helpers are accepted sources. B1's validation-transitions
module is currently writer-owned and may change; read-only reuse of its _lifetime,
_route, _attempt, _advance_accounting and _validation_sources recipe is permitted
for this unexecuted draft, but record observed hashes and exact dependencies for
root's later final transfer check. Do not edit or execute that module. If helper
signatures differ, coordinate via root, not private changes to someone else's file.

## Bounded draft scope

Draft genuine same-task ANSWERING/no-plan owner tests around two real valid
ControlledSearchReceiptStore instances A/B using the same real factory, worker
facet, repository, clock and budget-evidence signer. A and B have DIFFERENT valid
32-byte receipt roots but the SAME valid key identifier. Also a distinct store
instance A2 with identical A root/key must succeed. Use both actual decisions:
answered_with_citations and no_accepted_public_sources.

Establish real coverage/start/decision/owned reservation/owned route, actual
publish_plan/answer/consume, authentic first-pass transition, provider call
mark_sent/network-start/finish + attested usage + real guard settlement, and
validation transition commit/exit/ack. No hand-set owner phase/cursor/candidate,
seeded positive status/receipt/call/ledger rows or fake accounting/outcome DTO.
Synthetic draft content is fine, but positive expected receipt must come from
the real store preparation/builder over genuine sources, not a hand-made receipt.

Required cases (parameterize both decisions where applicable):
1. Prepare through A, issue genuine status_receipt, initial record through B:
   real HMAC rebuild mismatch rejects before receipt INSERT; no current/index
   advance or source. Affirmative original rollback/full exit; same owner/token
   continuation via A/A2 succeeds once with original sealed expected bytes.
2. Prepare through A, write through A and cause a real original SQL failure after
   receipt source INSERT/before bind CAS (real trigger or forwarding observer).
   Verify source/current/index rollback together and actual outcome/ack. Resume
   through B rejects without INSERT; then eligible same-token continuation through
   A/A2 succeeds exactly once at r+1 without fresh preparation or clock choice.
3. Commit through A with genuine full original commit/exit/ack but lost result
   delivery. B committed-read continuation rejects even when sealed==stored;
   A/A2 returns genuine persisted canonical receipt read-only, no claim/bind/ack,
   SQL mutation, revision advance or fresh preparation. Preserve original terminal
   SQL null session while actual permit admission still binds the original owner.
4. Advance trusted clock between rollback/commit continuation; retain original
   captured_now and settlement-derived occurred_at. Same-root object identity
   must not be authority. Check exact source/current/index/phase/v/cleanup=false
   and retained reservation/route/call/ledger/receipt tuple for successful writes.
5. At least one genuine valid changed draft value/order with same route/UUID is
   rejected against sealed original before INSERT, not merely rejected at invalid
   model construction. Assert private draft/prepared/envelope/permit repr cannot
   expose the synthetic marker once those required representations exist.

Observe real original outcomes via forwarding native wrappers only; no fabricated
transaction state or success-only fake owner. Counter instrumentation may observe
actual SQL/signing/prepare boundaries, but never replace financial/signing/repo
checks. Preserve primary failure via fixed opaque direct BaseException.add_note
inside narrow suppress(BaseException), never secondary str/repr/override. Drain
retained real native resources; lifetime-only fixture teardown is not D cleanup
success. No skip/xfail/expected D failure substituted for a positive assertion.

The missing C store/bridge/repository APIs are prerequisites; list them honestly,
not a behavioral RED or import failure. This draft does NOT cover the complete
codec corruption/bounds matrix, general owner/cancellation/close races, full B2
workflow ordering, all branch forwarding, predecessor migration or D cleanup.
Keep those required future gates explicit; do not claim full C acceptance.

## Artifact handback and holds

Write search-status-receipt-signing-preparation-report.md with helper provenance,
case matrix/count, exact missing prerequisites and uncovered contract gates;
full-source .new-file.patch against /dev/null and -manifest.sha256 with source/
patch/report hashes. apply_patch for authored files. Return explicit source
handback; stop editing after freeze. ROOT must read final source/report and
explicitly transfer runtime before collection. No module flag grants permission.

No Git writes/commits/cleanup/newworktree/install/download/sync/uv run/network/
browser/listener/SSH/VPN/Reachy/native capture/installedDB/Keychain/realcredentials/
process discovery/PID kill. B1 remains sole runtime/source owner of its files.
