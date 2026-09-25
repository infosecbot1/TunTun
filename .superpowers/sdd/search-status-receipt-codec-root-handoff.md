# Receipt codec draft — root review and explicit transfer

2026-09-23. Root fully read final370-line source db4c31/cfee74 and complete184-line
report cfee74. Fresh manifest check cc0eac verifies all three test/patch/report
entries. Source75de4d951ef37ebf3d1bfeef54ac221672ac2ba00a062bd20080ef633cebcba3;
reportba4456fcd2d2384eb5f3dd274c7fd45fb9718ffa52b68118d52e24e17dad5f0b;
patch1004082338f4fb56b61f60bc8a99652d3db3f4bb449db5e356c215c3614ec59c;
manifesteb9e99e83bd7f3c56885e0d8f028afe798950b50a5673452743287ec5adf53d8.

Root independently inspected actual shared parser token/depth/container/byte
checks and strict canonical behavior, actual public receipt/excerpt models and
signing baseline helpers cc0eac. Source-only count79: 2/10/14/15/21/5/2/3/7.
No runtime, import, collection, SQL or static execution occurred in preparation
or this root review. Missing C APIs remain prerequisites, not behavioral RED.

Disposition: suitable to transfer with the stated coverage limits. Genuine
baseline obtains expected receipt solely from real source preparation. Pure-codec
altered-content round-trip cases correctly distinguish structural decoding from
HMAC/financial authority and never replace authentic permit bytes. Generic parser
limits are explicit separate controls, not proof of a schema-valid maximum receipt;
unknown padding rejection cannot establish a particular guard fired first.
The final C source must independently enforce nested receipt32768 as required.

The non-repr test observes the actual closed envelope through the current
receipts.parse_contract_json binding. If legitimate final factoring changes that
observation point, report exact source evidence and retain actual envelope repr
proof; do not add a production test hook or silently weaken to draft-only checks.
Codec remains non-signing/non-clock/non-SQL. Source formatting is unexecuted;
writer may apply Ruff as disclosed mechanical formatting and record its delta.

Explicitly TRANSFER/ACTIVATE tests/integration/search/test_search_status_receipt_codec.py
to /root/answer_path_implementation under its existing sole-runtime release.
The preparer has frozen and returned this source; no concurrent writer remains.
Writer must capture this exact before-image, include final delta/hash, reconcile
the signing helper before collecting, then run the staged genuine gates. This
adds this ONE named module to the exclusive test scope and final explicit-file
command; no other held draft is activated. Its preparation artifacts stay frozen.

All broader B2/C source/signer/race/caller and D/lifecycle/Phase1 obligations remain.
Root and peers remain SOURCE ONLY; runtime stays with the answer-path writer.
