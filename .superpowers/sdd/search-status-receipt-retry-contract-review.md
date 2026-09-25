# Receipt continuation contract — independent source review

2026-09-23. SOURCE ONLY. **Critical 0 / Important 0 / Minor 0.**

The combined preparation report, signing amendment and root adjudication are
consistent with the adopted source-writer contract and inspected source seams.
No material contract correction is recommended. This is a review of future
preparation, not implementation acceptance, test evidence or a runtime release.
Route acceptance still precedes the receipt group; its focused brief must use
the then-accepted final budget/route sources.

## Contract checks

Paths abbreviated below: `search/` is
`apps/core/src/tuntun_core/services/search/`; `repository` is
`apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`;
`contracts/` is `packages/contracts/src/tuntun_contracts/`. Document references
without a directory are in `.superpowers/sdd/`.

1. **The exact original input is retained without introducing authority.**
   Root adjudication 19–35 adopts the amendment's replacement envelope, not the
   obsolete key-ID-only items in preparation §2. Amendment 44–105 seals the full
   ordered draft, captured time, verified call ID and complete expected receipt;
   permit sources independently carry the acknowledged validation tuple. This
   supplies what UUID5 and minimized SearchReceipt cannot reconstruct
   (`search/receipts.py:706–738,817–877`; `contracts/search.py:279–315`). Frozen
   private fields, explicit non-repr handling, one existing permit slot, and no
   secret root/store/owner references are expressly required. The one-megabyte
   envelope is a new private preparation bound adopted by root, not an asserted
   pre-existing public receipt limit. The nested 32,768-byte limit already exists
   at `receipts.py:51,1018–1033`; JSON depth/container/token defaults, duplicate-key
   rejection, strict model and canonical checks exist in `contracts/base.py:
   83–92,133–141,167–270`. No parser-capacity or public-contract expansion is needed.

2. **Concrete callers and issuance order are specified.** Preparation 135–205
   defines store preparation/record/resume/read signatures, actual handoff issuer
   and lookup, required SearchReceiptWriterPort operations, and the shared
   `_record_receipt` helper. Amendment 115–131 requires the genuine read to exit
   before issuance; the caller keeps validation key/revision/full sources and
   compares the new permit fence before opening the write. The helper covers
   normal output and both actual limitation entries at `two_pass.py:214–219,
   245–261,270–294`. Current `two_pass.py:49–50` has only unowned `record -> object`;
   this is an explicitly assigned future migration, not an overlooked usable
   interface. Workflow port/factory/body and real bootstrap propagation remain
   required by preparation 292–310 and source-writer §§1/4/5.

3. **Receipt preparation does not replace validation's prerequisites.** The
   adopted source-writer report §4 requires workflow to capture the acknowledged
   first-pass key/revision, then genuine settled-success preflight, unchanged
   tuple/fence, and validation transition commit/exit/ack before source validation.
   Root receipt adjudication 64–68 expressly preserves these steps; preparation
   166–205 retains their resulting acknowledged validation fence. Actual
   `two_pass.py:191–214` currently enters the loop after result checks, workflow
   `:939–971` does not yet forward the fence, and repository `:509–594` presently
   rejects source-bound transitions. These are named future integration gates.
   A receipt-only helper implementation would therefore not satisfy this contract.

4. **The signing amendment closes both preparation/write and rollback gaps.**
   Actual `receipts.py:743–767` accepts distinct valid roots under one key ID;
   `contracts/commitments.py:8–47` derives HMAC keys from the root while retaining
   key ID as metadata. The amendment's genuine preparation builder plus complete
   canonical rebuild equality before INSERT (118–143) pins the original output
   even when no persisted receipt survives rollback. Committed continuation
   requires rebuilt == sealed expected == canonical stored bytes (144–150),
   so returning expected or persisted bytes without rebuilding is forbidden.
   The two valid same-key-ID/different-root stores, same-root/different-instance
   positive, and initial-record/rollback/committed-read cases at 170–192 test the
   actual gap without making object identity or a mocked signing failure proof.

5. **Finance remains genuine and success-only.** The shared verifier reopens the
   canonical route, budget turn binding, consume marker, sole call and ledger
   (`receipts.py:268–510`), verifies provider usage (`:564–650`), and calls the real
   `budget/guard.py:320–462` recorded-settlement verifier. Pricing and usage HMAC
   checks are supplied by `budget/evidence.py:151–205,336–438`. Receipt creation
   remains succeeded/settled only (`receipts.py:914–949`), with original captured
   time bounding source chronology and excerpt validity (`:880–911`). Amendment
   118–150 retains verified call ID, matches the acknowledged tuple, compares
   ledger/charge/settled_at and reopens proof in the final callback/read snapshot.
   Expected receipt is an equality baseline, never a replacement finance proof.
   Same-ID coherent settlement substitution is specifically in the required
   negative matrix; occurred_at remains settlement time, distinct from captured_now.

6. **Real owner and original-transaction semantics remain intact.** Handoff
   `:285–316` suspends the deciding task and resumes the exact plan/admission as
   ANSWERING with no plan. Preparation 207–279 correctly uses that resumed owner,
   differentiates rolled-back validating r from committed answered/rejected r+1,
   and keeps original admission when the terminal SQL session is null. Current
   bridge `:689–795` supplies original outcome/complete-exit acknowledgment and
   same-token retry; `:797–873` fences close, suspension and finish. Proposed
   receipt lookup rejects close, supersession, pending/unknown/incomplete and
   wrong task/record, and is repeated after complete committed-read exit. Actual
   `workflow.py:915–937` and `two_pass.py:172–181` abandon escaped failures through
   owned cleanup and citation dismissal; preparation §4 preserves that boundary.
   The private continuation grants neither automatic recovery nor public re-entry.

7. **Atomicity, no repair, and complete scope are explicit.** Root 47–62 and
   preparation 230–279 require claim before any source write; final proof, strict
   rowcount-one insertion, repository require_claim/bind/index/current CAS and
   candidate share the original transaction. They replace the equality adoption
   at `receipts.py:972–994`. Missing canonical source/index/current fails without
   reconstruction. Repository `:1138–1275` supplies existing source/terminal phase
   proof; future bind and exact committed verifier remain required. The adopted
   full caller migration, genuine predecessor0022 exception, same facet/repository
   wiring, real failure/cancellation/race tests and later lifecycle obligations
   remain in preparation §§4/5 and root 70–83. No new limit policy, retention
   archive, Gate B decision, terminal-policy change, or completion claim follows.

## Evidence identity and limits

Fully read all three requested receipt documents and matched their supplied
SHA-256 hashes; read the source-writer report and adjudication, applicable route
adjudication/budget continuation rules, and relevant repository blueprint source,
ownership and receipt/close sections. Inspected source anchors above directly.
The using-superpowers skill exempts dispatched subagents; receiving/requesting
review skills supplied the source-verification and severity rubric. No children,
Python/SQL runtime, imports, collection, static checks, Git operations, installs,
external/credential/device operations, cleanup, or production/test edits occurred.
The sole write is this new review. Concurrent budget-owned source observations
below are evidence identities, not frozen budget acceptance or release inputs.

```text
receipt root adjudication  3d2a347556f625bc001d4a523a1a2c4bd30e4cc2c3e273bff27f4f50ad24d826
receipt preparation        7a406513392bc0e3679a5d8d2be3b557a7df9a28e52da23eaba212f25fe2feb8
receipt signing amendment  be5d7f3f97f9ae6e00e16c6f87cb905bf8d75bdbc407d0f6ee5e3118dfe8e379
source-writer report       ef2465afd086f65873f654f7d48db5d145ef266e003d161ecbe004f35df28ac1
source-writer adjudication 89554365a6650f07bda4007b921695a9b4c78b0ca08fd543843189ef8051519b
receipts.py                68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5
two_pass.py                3557a007a1216f61e901e806928e3a6b0bbbbfdef7ccec442f33a252b1826a8f
operation_handoff.py       b08c0ee5f5460ba312f6f94a9683ee6d1a4d2f3429eb54d0c967702ce786b655
status_writes.py           ca842e989002067d24a0ee1e4da2571ed47d2ea2ad9ad06fbd40ef742bdc942e
workflow.py                805083a59856bc32f66a6cd3365541b6e53b43a483d1af40b2a0d0e51c72ee8f
repository                 6ca60279717221493fa4a74edfb2bb8fde61da9313f4d5bc9b1d1466f6b02e7a
contracts/search.py        9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07
contracts/base.py          312f687974cf11f13fd0cd2e7a225a300fb37b2207141961f5a4e21f8efeba1b
contracts/commitments.py   812bc39bffbad7a0a18cad04fb5b3de29ccc9c93f2025ac05af9fff2ee7f19e6
budget/guard.py observed   37b18b0fb796a534f5bb12b29e8254e0e07f49f750fb4b7d79bcf0ad6ad0d4ad
budget/evidence.py         8012e9d10d1a68a0752cc6b3adbe63eb1d9e7d0133d7b8dd98cf4a0982b67273
bootstrap/container.py    56c8e7734da39b997206facc4995cdc8cc6b334a645aa8f293b731b54bf3e4f4
```

Disposition: no contract finding; proceed only to the already-required focused
preparation after accepted predecessor sources. This review grants no receipt
implementation/runtime approval and accepts none of the unexecuted proof matrix.
