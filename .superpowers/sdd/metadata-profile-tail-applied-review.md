# Metadata profile-tail applied source review

**Spec verdict: ACCEPT. Quality verdict: ACCEPT.** No concrete source blocker found for these two definitions / four original cases. This is independent source acceptance, not a runtime or broader readiness claim.

## Exact scope and reconstruction

- Before-image: `/private/tmp/tuntun-metadata-tail.5GONfy/before.py`, SHA-256 `2020b0d12625354ea63fccf26e5290a191f6ed66ec1126e10db75cce196c68ab`, 57,800 characters.
- Complete reviewed proposal: `metadata-profile-tail-proposal.md`, SHA-256 `4687dfebfb0f6c15665e2fbc50e55543072e4a3097196a33b2f97b06c374e26b`.
- Applied source: `tests/integration/storage/test_owner_metadata_views.py`, SHA-256 `d5abcf60bf0ee06c8a5ede8efef91b2d31fa5d98c9a2bbd5fd2420215929daf7`, 59,046 characters.
- Independent pure-text reconstruction replaced exactly the two complete decorated definitions with the proposal's two Python blocks and matched the entire current file exactly. Both applied blocks are byte-identical to their proposed replacements; no formatter suffix exists. Every other byte is preserved, including imports, existing accepted profile helper, legacy helpers/runtime, all enrollment definitions and the previously accepted transaction-order test. This independently supports ROOT's separately reported preservation check without rerunning its AST/static commands.

## Original predicates and actual dependency checks

`test_wrong_household_and_exact_input_fail_before_source` retains the complete original measured body after only its exercise indentation and `rt.reader` to local real `reader` substitution. Pure-text comparison was exact: all three context/identifier pairs, all three invalid filters, both exception tuples, ordering, statement-buffer clear and strong `rt.statements == []` assertion remain. Reader construction happens before the measurement window and opens no original. The actual reader validates these context/identifier/filter shapes before entering its factory; the canonical worker itself issues no SQL. This remains a pre-source denial test, not a narrowed metadata-query-only observation.

`test_invalid_lookahead_shape_precedes_every_label_decode` retains all three original parameter values, the maximal literal subject UUID, the complete corruption dictionary plus execution statement, and the entire decoder-tripwire/read/denial body. Independent normalized text comparisons of the latter two bodies were exact. The seed and corruption still commit as two separate transactions in original order. The same unfiltered `ProfileFilter(limit=1)`, class-level decoder monkeypatch and `owner_metadata_unavailable` reason are retained.

The lookahead relation is genuine: the accepted owner and added adult retain the common original creation time, and the accepted owner UUID sorts before both lowercase and deliberately uppercase maximal target text. The actual query orders by creation time and ID, fetches `limit + 1`, and validates all snapshots before the reader decodes any returned label. The mutation therefore remains on the second, nonreturned row. No filter, owner timestamp/class/label rewrite or easier one-row denial replaces that relation. The valid owner's different plaintext label is immaterial because this test forbids every decode.

The existing `persona_metadata_runtime` aliases accepted `identity_base` custody and validates its synthetic stored session against the actual current fixture credential using the real authority service. Its synthetic seed does not assert genuine WebAuthn issuance or family qualification. Both replacements construct the actual reader with that same household/factory/clock/keys/authority. Each uses one `_canonical_await` exercise. `_accepted_profile` invokes only `_canonical_sql`; the explicit mutation callback also uses `_canonical_sql` and returns `None`. There is no nested canonical worker, escaping SQLAlchemy Row/cursor, raw engine transaction, second factory, new authority or local closer. Existing fixture cleanup ownership is unchanged.

## Evidence boundary

Only source reads, fresh hashes and pure-text comparisons were performed for this review; this report is the only new file. ROOT separately reported AST chunk `16624c` and successful Ruff/format chunks `ae93fb` / `acd82f`. Its focused run was still pending in the assignment (`6017`); no result is inferred here. Four cases are preserved by source expansion (one singleton plus three mutations), not newly claimed collected or passing cases. Remaining legacy enrollment migrations, whole-module/suite execution, installed/home behavior and broader Phase 1 completion remain outside this acceptance.
