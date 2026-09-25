# Remaining enrollment metadata — applied source review

**Spec: ACCEPT. Quality: ACCEPT.** No concrete applied-source or ownership blocker found for the six definitions / thirteen original cases. This closes the applied source review, not the pending cumulative execution audit or legacy-fixture retirement.

## Exact reconstruction and scope

- Before-image `/private/tmp/tuntun-metadata-final-tail.x46m0a/before.py`: SHA-256 `7adddda7aee47e9206768d8d9cd540b05c3f02c5c376967555240c06dcb7c85a`, 63,631 characters. It exactly matches the source used in the independent proposal review.
- Complete proposal `metadata-enrollment-tail-proposal.md`: SHA-256 `afad243ad9fe040eb27b6b946cca845aaf27f94c10ff234226ce5a3e08f0ddc7`.
- Final applied `tests/integration/storage/test_owner_metadata_views.py`: SHA-256 `090e2de800bfd33e4abb93ddab0960277e24ff66549316c4458575a0284203f1`, 68,059 characters, freshly rechecked.

Independent pure-text reconstruction using exactly the six complete proposal blocks produces 68,087 characters. Applying only the two recorded formatter collapses—the foreign-household canonical await and the backlink test's first enrollment await—produces the entire final file exactly, including its final newline. No other delta exists. The complete applied diff was also read. All imports, helpers/defaults/SQL, legacy runtime definitions, first-36 replacements and other neighboring bytes remain unchanged. This independently supports the saved ROOT AST report that all 51 neighboring top-level nodes/imports/helpers and the original expressions are preserved.

## Applied semantics and custody

The applied code is the previously accepted proposal, with layout-only changes. All original assertions, eight malformed parameter tuples, exact times/IDs and SQL values remain. In particular:

- The revocation test performs the real `biometric_templates.revoke_subject_modality` call at `NOW +2 minutes`, checks exactly one returned record, commits, exits the actual owned original, and only then rereads. Approved state/closed time remain unchanged and both schedule fields become `None`; no fake repository result or direct SQL substitute appears.
- The foreign-household test retains three setup commits, its deliberately unchanged receipt household/foreign-subject relationship, all three unavailable requests and the empty in-scope adult page.
- The extra-backlink denial occurs before a separate transaction deletes the extra template and marks the original template revoked too early; the second denial is preserved. The adult test likewise reads/denies the unexpected child-style expiry before its committed expiry-removal/late-creation update and second denial. Neither pair collapses into one final state.
- The snapshot test retains all eight original tables, `SELECT *`, every row and `ORDER BY 1`. Nested builtin tuples are eagerly materialized inside the callback, preserving every stored scalar without exporting SQLAlchemy Rows/cursors. Both snapshots roll back and exit before the next operation. All three original payload-decoder tripwires cover the successful reader call and both snapshots.

The real metadata reader and actual current-owner authority use the same accepted factory/clock/keys. Both existing setup helpers own canonical SQL only; outer setup workers settle sequentially before each separate exercise. Mutation and snapshot callbacks return `None` or closed builtin data. No nested canonical worker, raw engine transaction, new factory/native owner, original transfer or local finalizer was introduced. The real revocation original uses `owner_original`, whose exit/release checks finish before read-after. Existing accepted fixture cleanup remains the sole native lifetime owner.

Synthetic historical receipt/template bytes and stored session inputs remain explicitly metadata/repository fixtures; this is not new proof of consent issuance, enrollment qualification or WebAuthn ceremony. No production/shared-fixture change or helper retirement occurred.

## Saved evidence inspected

`metadata-enrollment-tail-focus-launch.json` selects exactly the six reviewed definitions under ROOT's existing bounded native supervisor. Its saved terminal `42c1d1` reports exit 0, **13 passed, 2 warnings in 10.55s**. This is the focused result, not an additional disjoint batch or a whole-module result.

The initial static artifact records successful Ruff/AST and the expected formatting failure containing exactly the two layout changes independently reproduced above. Final static artifact records formatter application `d1d184`, Ruff `d593ba` exit 0, format check `73d088` exit 0, and AST `ac2b2e` exit 0. No static check was rerun by this reviewer. The formatter changes no expression, SQL, oracle or ordering.

The planned 89-case selection is not accepted here as completed evidence. No current broader suite, installed/home, controlled-search/Gate B or Phase 1 readiness is claimed. Legacy helper/fixture removal still requires the separate caller/import audit. Review work was limited to read-only source/artifact/hash inspection, pure JavaScript reconstruction and this Markdown report; no Python/import/runtime/native/Git/network or source edit was performed.
