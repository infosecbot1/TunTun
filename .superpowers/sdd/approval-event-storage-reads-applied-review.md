# Event-storage reads applied-source review

- **SPEC: PASS**
- **QUALITY: PASS**

No blocking or advisory findings. The frozen applied image is an exact, bounded implementation of the accepted reads proposal after formatter-only layout normalization. This is an applied-source/static-evidence review, not a new runtime claim.

## Frozen pins

- Before image `/private/tmp/tuntun-event-storage-final.cAuKKW/reads-before.py`: `ea07b15c4bff15ea884be101a485a4ae2be5083cf6aaae2c68b4386cf0b5207a`
- Applied image `/private/tmp/tuntun-event-storage-final.cAuKKW/observers-before.py`: `d56aab0b115e7c4d701700174511b381cf0ea319f1f4003f4c256848745acda3`
- Accepted proposal: `38f622ea1beb5f91b72777c5e30017eddbac61a55b0fda1aac2a41d3c0b68797`
- Exact-proposal review: `facd7558698f9df1d0b4b71121fbc72d64cde31350e8bdc73ab0d07e4d379625`
- Saved static record: `72ab0d91b6506ad03c7d7c59ed1b68607928d8084e6ff40bc1911a1a63ab92c9`

The `observers-before.py` name correctly denotes the event source after reads application and before later observer work. Reviewing the frozen pair avoids dependence on subsequent live-source changes.

## Applied boundary and exactness

The ordinary diff is confined to the five approved definitions and the insertion of `_accepted_stored_pair_source_scalars`. There are 41 before definitions and 42 after definitions; that helper is the only added name, no definition is removed, imports are byte-identical, and every pre-existing non-target definition/helper body is byte-identical. No observer body or unrelated test changed.

The helper is text-exact to its proposal fence. Each applied target matches its proposal's statement inventory exactly. Per definition, the applied/proposed counts for assertions, `pytest.raises`, SQL calls, explicit rollback, `_rows` readbacks, `_pair_source_scalars` readbacks, UUID construction, canonical await, and custody observation are identical. Totals remain 23 assertions, two narrowly scoped raises, five directly owned originals, five canonical awaits, and five final custody observations.

The original parameter values and order remain exactly `4 + 4 + 14 + 1 + 16 = 39` cases. The singleton indirect lockout axis adds no cases. Authenticated pair equality, the bool-only synchronous native callback, legacy `None`, both rejection scopes, event-tolerant controls, source-change polarity, executed-parent success, same-transaction readbacks, unconditional rollbacks, and all original post-rollback event/request/source comparisons are present.

All original real mutations and SQL semantics remain: request/event deletion, marker mutation, raw event insertion, payload corruption, commitment cross-linking, source drift, and executed status/receipt update. Formatter changes only collapse or wrap signatures, calls, assertions, method chains, and adjacent string literals; the resulting SQL text/parameters and expression structure are unchanged.

The new source-scalar helper uses the exact `_pair_source_scalars(tx, key)` callback, unconditionally rolls back, proves rolled-back outcome plus exit/terminal release, and returns the detached tuple only after the owned context exits. Existing `_pair_source_scalars` and `_stored_pair_source_scalars` remain byte-identical.

## Saved static evidence audit

The saved record's terminal command has exit code `0`, chunk `ac6f5b`, and source hash exactly equal to the frozen applied image. It reports: five exact normalized original bodies/matrices, 23 assertions, two raises, five originals, all six proposal blocks exact, and 21 other tests plus all existing helpers/imports unchanged. Ruff check passed and formatter check reported the file already formatted.

The recorded initial exit `1` is non-semantic: the AST/inventory verifier and Ruff check had already passed, while formatter check identified layout-only differences from inserting the literal proposal text. After formatting, the same verifier passed again against the final pinned source. The recorded formatter changes are limited to wrapping/collapsing equivalent source layout, including adjacent string-literal joins; no implementation correction was required.

Review method: frozen shell reads/hashes/diff, JavaScript-assisted definition and statement comparison, and audit of the saved JSON only, followed by this Markdown patch. I did not run Python, imports, static checks, native tests, Git operations, or edit source.
