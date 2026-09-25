# Owner Search Task 2 staged drafts — independent source review

## Scope and verdicts

This is a source-only review of the two unexecuted Task 2 test drafts in packet
SHA-256 `7b390d6bafeae380e01228ae2d03376aee73e5ad9fe5b227de8dfb3e61b7188d`,
against staging brief SHA-256
`c0861d5d58cd89fa4345a0b81f59593eb4b1099f09129d40c05a8f589d335aee`.
It is not production-feature acceptance.

**Spec verdict: Needs fixes for the draft-only authoring stage.** The positive
projection/catalog oracles match the frozen contract, but the negative boundary
matrix does not yet discriminate logical identity and canonical catalog validation
from weaker whole-record/value checks.

**Quality verdict: Needs fixes for the draft-only authoring stage.** The drafts are
clear and mostly concrete, but one Important oracle gap can let a materially
nonconforming implementation pass, and one Minor source-text assertion is broader
than the stated parity contract.

**Findings:** C0 / I1 / M1.

## Positive evidence

- The complete twelve-route fixture matches the frozen order and byte-for-byte
  English/Hindi labels in `apps/admin/src/app.tsx` and `apps/admin/src/i18n.ts`.
- The corrected `mem` oracle is exact: the profile `mem` is tier 0; both
  `Family + memory` (token prefix) and `Memory` (label prefix) are tier 1, ordered
  by route source and normalized returned label; the profile token-prefix follows;
  the backup substring is tier 2. No additional route in the twelve-route corpus
  matches `mem`.
- The remaining queries were checked against every route English label, Hindi
  label, route ID, and space-expanded route ID. Their expected candidate sets and
  tier/source/label/identity order are consistent: `privacy-access` resolves once;
  `Home`, `OpenAI`, `AI`, `Needle`, `Qwen`, the unknown term, and normalized-empty
  whitespace introduce no omitted route result.
- The normalization witness uses decomposed `e\u0301`, composed `É`, case changes,
  and three non-control Unicode whitespace characters while asserting the original
  decomposed label and original query are returned unchanged.
- Truncation is computed over eligible matches in the stated oracles: one eligible
  row plus more than `limit` nonmatches remains untruncated, while 24 eligible rows
  exercise limits 1, 8, and 20 after deterministic sorting. Duplicate profile
  labels with distinct UUIDs remain distinct and UUID text breaks the label tie.
- Route/profile/provider/backup result IDs, kinds, targets, canonical route/provider
  labels, exact profile/backup labels, and null descriptions are asserted with
  strict public DTOs. The backup fixture has the current lexical shape
  `backh_v1_` plus 72 uppercase base32 characters, and its namespaced result ID is
  exactly 101 characters with no raw backup UUID.
- The provider-default payload is complete for the current strict
  `ProviderDefaultsDocumentV1` hierarchy. The catalog cases correctly make Qwen
  presence, not `enabled`, control exact OpenAI/Qwen membership and order.
- Promotion-path resolution is correct: from `tests/contract/`,
  `Path(__file__).resolve().parents[2]` reaches the repository root and therefore
  reads the real admin sources rather than `.superpowers/sdd`.

## Important (should fix)

### I1 — Negative boundary oracles do not prove logical-identity or canonical-label validation

Evidence:

- In `owner-search-task2-staged-projection-test.py:372-392`, duplicate profiles and
  backups are represented by repeating the same object. A projector that rejects
  only duplicate whole-record equality can pass these assertions while accepting
  two `OwnerSearchBackupLabel` records with the same `backup_id` but different valid
  handles/labels. Both can match and produce two different public result IDs even
  though they are one forbidden logical backup identity.
- The invalid-catalog cases cover reversed route order and a repeated identical
  OpenAI provider, but not a catalog with the correct route IDs/order and altered
  English/Hindi labels, nor a correct provider enum/order with an altered canonical
  label. An implementation validating only ID/order membership would pass the
  current drafts while allowing noncanonical searchable/returned labels.
- `owner-search-task2-staged-catalog-test.py:125-131` rejects a mapping, but does not
  distinguish exact-type validation from `isinstance` acceptance of a
  `ProviderDefaultsDocumentV1` subclass. The brief requires an exact input type and
  strict reconstruction before reading it.
- `owner-search-task2-staging-report.md` consequently overstates that invalid
  identities, membership, values, and all non-exact scalar types are explicit in
  the drafts; the actual scalar negative is only a non-UUID profile ID, and the only
  non-exact container negative is a profile list.

Action: add discriminating negatives within the existing named tests: use two valid
backup records with the same UUID but distinct valid handles and matching labels;
reject a correct-ID/order catalog whose route or provider label is changed; and
exercise a valid model subclass (plus representative wrong exact scalar types) so
the future RED requires exact-type reconstruction rather than a broad mapping or
`isinstance` guard. Update the staging report's coverage claim if those assertions
are intentionally deferred.

## Minor (nice to fix)

### M1 — The i18n parity test prohibits unrelated key references outside the locale objects

Evidence: `owner-search-task2-staged-catalog-test.py:107-110` already asserts each
exact entry once inside each scoped locale object, which satisfies the requirement.
The additional `source.count(f'"{label_key}"') == 2` counts the whole module and
would fail if a route key were validly referenced elsewhere, even though both locale
objects remained exactly correct.

Action: remove the whole-file count, or scope both occurrence counts only to the two
locale object slices. Keep the exact entry assertions unchanged.

## Limitations and execution ledger

- Python, import, collection, compilation, pytest, SQL, Node, formatter, Ruff,
  mypy, typecheck, network, browser, installation, provider, credential, device,
  and real-database actions were **NOT RUN**.
- No behavioral RED or GREEN was observed. Syntax, importability, formatter
  conformance, exception types, runtime callability, and assertion outcomes remain
  for the later authorized callable-scaffold gate.
- The fixed Task 2 backup value proves projection namespace/shape only. Real token
  decode, randomness, tamper rejection, and cross-session/cross-household binding
  remain correctly owned by the Task 3 storage/security matrix.
- No `apps/`, `tests/`, configuration, package, script, dependency, production
  source, staged draft, or author report was edited. This review file is the sole
  write.

Reviewed draft SHA-256 values:

- projection: `b09d205e032e9da5e7cb3e52685f88ed01bcb5d8357ec571f16d8c20b5935fa9`
- catalog: `dc4673ebda6f935796b7bfa3a43288665cf0879405c3625aa206364e7f6d8cc7`
- author report: `0bba94a20db0a75bee66003c09117611f8cec0ecd5881bac175fb9c53d435ba6`

## Corrected-draft re-review (v2)

This section supersedes the original verdict for the corrected drafts while
retaining the original I1/M1 history above.

### Correction disposition

- **I1 closed.** `test_duplicate_logical_identity_or_invalid_catalog_fails_closed`
  now supplies duplicate profile and backup UUIDs with distinct record values. The
  backup witness is discriminating: both records have valid, distinct 81-character
  handles and valid matching labels, so whole-record equality or public-result-ID
  uniqueness cannot substitute for backup logical-identity validation. The same test
  now preserves route IDs/order while altering English/Hindi labels and preserves
  provider enums/order while altering OpenAI/Qwen labels. The interface test adds
  representative wrong exact scalar, container, and filter types.
- **I1 exact-defaults subfinding closed.** The catalog contract test still rejects
  the faithful mapping and now also constructs a complete valid
  `ProviderDefaultsDocumentV1` subclass and requires its rejection. This
  distinguishes exact-type enforcement from a permissive `isinstance` guard while
  retaining the complete provider-default fixture.
- **M1 closed.** The whole-module `source.count(f'"{label_key}"') == 2` assertion was
  removed. Exact once-per-locale entry assertions remain independently scoped to the
  English and Hindi object slices.
- The revised author report accurately narrows its boundary statement to
  representative exact-type tests and records the correction ledger without making
  a runtime, RED, GREEN, or Task 2 acceptance claim.

### Superseding assessment

**Spec verdict: Approved for the corrected draft-only authoring stage.**

**Quality verdict: Approved for the corrected draft-only authoring stage.**

**Current findings: C0 / I0 / M0.** Prior I1 and M1 are closed by the v2 packet;
no new finding was identified in the bounded source correction review.

The approved scope is only the two future test sources as unexecuted drafts. It does
not approve Task 2 implementation, callable scaffolds, production behavior, or a
behavioral RED/GREEN.

### Reviewed v2 evidence and limitations

- staging brief SHA-256:
  `c0861d5d58cd89fa4345a0b81f59593eb4b1099f09129d40c05a8f589d335aee`
- full v2 draft packet SHA-256:
  `0c7c65271822bb15055f45d009d8ae5206f5f5ae7c3b27743e14665c0fc67867`
- corrected projection draft SHA-256:
  `a5fb634120f72144c84ab7a32226f582f4c3888fd7ae5ee648c111db26927d27`
- corrected catalog draft SHA-256:
  `cfd7176182a1a63b823e652929f341ef0b4d8e889986b2e049170c35c670132c`
- corrected author report SHA-256:
  `46699d804ce54894adb3ef6f5f55cba435b712fd59961b615ef4fd8eec38165d`

Python, imports, collection, compilation, pytest, SQL, Node, formatting, lint,
mypy, typecheck, network, browser, installation, Git writes, credentials, devices,
providers, and runtime were **NOT RUN**. Syntax/importability, exception behavior,
format conformance, behavioral failure quality, and all test outcomes remain for the
separately authorized runtime gate. No staged draft, production source, or author
report was edited in this re-review; only this independent review was updated.
