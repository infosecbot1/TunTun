# Applied candidate-overflow review

Verdict: **SPEC ACCEPT; QUALITY ACCEPT. No blocking source findings.** Native singleton execution remains a separate gate; no runtime pass is inferred here.

Independently confirmed applied views module SHA-256 `a0715a616acc46631ce406137709f4ab351180a0e07565aa92f59be316443321`. Its complete decorated candidate definition is text-identical to the first Python block of accepted proposal `0ba1b57ce4be0b6c2b38c30f9e26129b7e699190a5099c5294907675c2c01ad2`, reviewed in `d857152a…`.

Compared complete frozen-before and current source using shell/JavaScript text reads: after replacing only this target block with a common marker and ignoring final trailing whitespace, all other source text is identical. Thus no other helper, import, decorator or test body changed. The supplied diff matches the inspected scope; its other hunk removes only the final extra blank line. Frozen `candidate-before.py` hashes to `9e3fb8736f4e478a1245183eee8cc4829c2fb652b864131c98973400a2d8006d`; removing that final blank line yields the expected `b5503d7257c3fdddeb1f3ce85e18983d74b5ef48a5eed07925a276b1f5337972` baseline.

Applied behavior preserves the five exact SQL expressions, count assertions, persisted-column selection and UUID rules. Exactly `4097 - baseline_candidates` rows are inserted in one native callback / one owned original / one commit, with exact final 4097 count; no per-row commit, bulk split or row escape occurs. The callback returns `None`. Initial budget staging remains genuine through the accepted producer/stage helper, not fabricated signed evidence.

One canonical exercise owns setup, bulk insertion and real-reader invocation. The reader still uses limit one with narrow `ValueError` expectation, and the original delegated instrumentation retains all four exact oracles: started true, completed false, selection false, support false. Setup, bulk commit and controller failures are outside that expected-error scope. Existing helper commit/rollback/actual-exit/release semantics apply; there is no new factory, authority, registration, cleanup primitive or timeout.

Read `verify-candidate.py`: its checks compare the exact proposed AST, entire original setup/bulk/reader bodies after the documented substitutions, single canonical/SQL calls and all other top-level nodes. ROOT reports GREEN and Ruff/format pass; I did not execute those tools. Independent full-text comparison above supports source scope without relying on a reported AST result.

Next gate is the unchanged bounded native singleton, including actual release and fixture teardown. Ten-second feasibility remains unknown. A timeout or unproved cleanup cannot be accepted or repaired by increasing the limit, shrinking 4097 or splitting the atomic transaction.

Applied diff SHA-256: `bbfc40346d9682ccfad92901ae327f4683046c7aac144f771a77e9bdcdf6cf37`. Only shell/JavaScript source/search/hash/text comparisons and this Markdown write; no Python/import/static/native/test/Git/network execution or source edit.
