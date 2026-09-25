# Owner Search Task 2 staged-test report

Status: **DONE_WITH_CONCERNS for staged authoring only**. The concern is expected
and mandatory: neither draft has been imported, collected, compiled, formatted,
linted, typechecked, or executed, so this report makes no RED, GREEN, runtime, or
Task 2 acceptance claim.

Requirements source: `.superpowers/sdd/owner-search-task2-staging-brief.md`, corrected
SHA-256 `c0861d5d58cd89fa4345a0b81f59593eb4b1099f09129d40c05a8f589d335aee`.

## Owned artifacts

- `.superpowers/sdd/owner-search-task2-staged-projection-test.py`
- `.superpowers/sdd/owner-search-task2-staged-catalog-test.py`
- `.superpowers/sdd/owner-search-task2-staging-report.md`

No `apps/`, `tests/`, configuration, package, script, dependency, or production
source was edited. No callable scaffold was created.

## Test-to-requirement coverage

| Requirement | Draft coverage |
|---|---|
| English, Hindi, hyphenated route ID, and spaced route ID resolve to one canonical route result | `test_english_hindi_and_route_id_terms_map_to_one_route_result` |
| NFC, casefold, and Unicode-whitespace normalization preserve the original combining label | `test_nfc_casefold_and_unicode_whitespace_match_without_rewriting_label` |
| Exact, label-prefix, token-prefix, and substring tiers order correctly | `test_exact_prefix_token_prefix_and_substring_match_tiers_are_ordered` |
| Populated four-source unknown search and normalized-empty search return exact empty non-truncated views while echoing the query | `test_unknown_term_and_normalized_empty_query_return_empty_without_truncation` |
| Authorized nonmatches neither consume the limit nor cause truncation | `test_nonmatching_candidates_do_not_contribute_to_limit_or_truncated` |
| Route/profile/provider/backup identity, source ordering, exact labels, and duplicate profile-label preservation | `test_source_label_identity_order_and_duplicate_label_preservation_are_exact` |
| Limits 1, 8, and 20 operate after complete-corpus matching across 16 profiles and 8 backups and detect the extra eligible row | `test_limits_one_eight_twenty_and_truncated_use_complete_authorized_corpus` |
| Searchable providers are OpenAI plus optional Qwen only | `test_provider_membership_is_openai_plus_optional_qwen_only` |
| Exact result IDs, target routes, null descriptions, 101-character backup namespace, and absence of raw backup UUID | `test_result_ids_targets_and_null_descriptions_are_exact` |
| Duplicate profile/backup UUID identities with distinct record values, invalid order/membership, and altered canonical route/provider labels fail closed | `test_duplicate_logical_identity_or_invalid_catalog_fails_closed` |
| Exact four-argument projection interface, scalar-only slotted/frozen records, representative wrong exact scalar/container types, and absence of body/summary/provenance/device inputs | `test_projection_interface_has_no_body_summary_provenance_or_device_input` |
| Twelve route IDs, order, and exact English/Hindi values | `test_catalog_has_all_twelve_routes_in_exact_server_order_with_exact_labels` |
| Every exact quoted `route.<key>` entry appears once in each locale object | `test_i18n_has_each_exact_english_and_hindi_route_entry_once_per_locale` |
| Every exact `{id, labelKey}` registration appears once in the client route array | `test_app_registers_each_exact_route_id_and_label_key_pair_once` |
| Catalog builder rejects both a faithful mapping and a complete valid subclass rather than accepting a non-exact defaults object | `test_catalog_construction_rejects_non_exact_provider_defaults_object` |
| Qwen-null yields OpenAI only; Qwen-present yields exact OpenAI/Qwen order for both enabled values | `test_catalog_provider_order_depends_only_on_optional_qwen_presence` |

## Source checks performed

Read-only inspection covered:

- `apps/core/src/tuntun_core/api/owner_admin_dtos.py` for the frozen public search
  filter/view/result constraints and route/result literals.
- `apps/core/src/tuntun_core/services/providers/defaults.py` for the complete
  `ProviderDefaultsDocumentV1` hierarchy and exact strict synthetic values.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py` for the
  real ASCII `backup-` / `post-deletion-` confirmation-label grammar.
- `apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_tokens.py` and
  `tests/unit/api/test_owner_backup_tokens.py` for the `backh_v1_` plus 72-character
  uppercase base32 handle shape.
- `apps/admin/src/app.tsx` for the twelve exact route/label-key pairs.
- `apps/admin/src/i18n.ts` for both exact locale tables.
- `tests/unit/api/test_owner_approval_projection.py` and
  `tests/contract/test_owner_admin_dtos.py` for local test idioms and strict DTO
  construction.
- `.superpowers/sdd/owner-search-task2-staged-independent-review.md` for the accepted
  draft-only I1/M1 findings and their discriminating witness requirements.

Source-only counts found eleven required projection tests and five catalog contract
tests. The route fixture contains twelve ordered entries. Ordinary backup fixtures
use valid ASCII confirmation-label shapes; the Unicode fidelity fixture is a profile.
No mocks or mock-owned outcomes are present.

## Assumptions and promotion notes

- The drafts import the future real modules directly and are intentionally
  uncollectable until the exact callable scaffolds exist. Missing imports must never
  be reported as the behavioral RED.
- Promote the projection draft to
  `tests/unit/api/test_owner_search_projection.py` and the catalog draft to
  `tests/contract/test_owner_search_catalog.py`; do not execute them from
  `.superpowers/sdd`.
- The catalog source-parity root is deliberately `Path(__file__).resolve().parents[2]`,
  which resolves from the future `tests/contract/` path rather than depending on the
  staging directory.
- Promotion and the first test run remain gated on Task 1 connected-503 acceptance
  and the exact Task 2 callable scaffolds described in the brief. The first eligible
  run must collect successfully and fail on concrete Qwen/matching/order/ID/label/
  truncation behavior.
- Strict boundary assumptions are explicit through representative tests: non-exact
  scalar/container types and a valid top-level model subclass raise `TypeError`;
  invalid values, logical identities, order, membership, or canonical labels raise
  `ValueError`.
- The projection limit fixture stays within the hard bounds: 16 profiles and 8
  backups. The fixed randomized-looking handle has the real 81-character shape, and
  its namespaced result ID is asserted as 101 characters.
- The provider-defaults fixtures are complete strict models. Qwen presence, not
  `qwen.enabled`, controls membership; no provider health/readiness/evidence field is
  consulted.

## Draft hashes

- Projection draft SHA-256:
  `a5fb634120f72144c84ab7a32226f582f4c3888fd7ae5ee648c111db26927d27`
- Catalog draft SHA-256:
  `cfd7176182a1a63b823e652929f341ef0b4d8e889986b2e049170c35c670132c`

The report's own hash is intentionally supplied at handoff rather than embedded in
the file, because embedding it would mutate the hashed artifact.

## Execution ledger and self-review

- Python / pytest / import / collection / compilation: **NOT RUN**.
- SQL / Node / formatter / lint / mypy / typecheck: **NOT RUN**.
- Git writes / install / network / browser / listener / device / provider / VPN /
  credentials / Keychain / real database: **NOT RUN**.
- Behavioral RED: **NOT OBSERVED**.
- Task 2 runtime verification and acceptance: **NOT CLAIMED**.

The source review checked exact test names, route count/order, locale and app parity
assertion shape, complete provider-defaults fixture fields, valid backup label/handle
shapes, all four result classes, tier ordering, deterministic UUID tie-breaking,
limits/truncation, duplicate identity failure, frozen/slots expectations, forbidden
private fields, and promotion-path behavior. Because execution is forbidden, syntax,
importability, formatter conformance, exception behavior, and assertion outcomes
remain for the authorized behavioral RED gate.

After independent review found that query `mem` also token-prefix matches the
`Family + memory` route, the oracle was corrected to include `route:family` before
`route:memory`. A source-only re-audit enumerated every other test query against all
twelve English labels, Hindi labels, route IDs, and spaced route IDs; no additional
route candidates were found.

## Independent-review correction ledger

The accepted I1 finding was corrected inside the existing named tests:

- Duplicate-profile rejection now uses one UUID with two distinct matching labels.
- Duplicate-backup rejection now uses one UUID with two distinct valid 81-character
  handles and two distinct matching valid ASCII confirmation labels.
- Canonical catalog rejection now changes English and Hindi route labels while
  preserving all route IDs/order, and changes OpenAI/Qwen labels while preserving
  provider enums/order.
- Exact-type coverage now rejects a complete valid
  `ProviderDefaultsDocumentV1` subclass as well as a faithful mapping, and includes
  representative wrong UUID/text/container/filter types.

The accepted M1 finding was corrected by removing the whole-module route-key count.
The contract retains exact once-per-locale assertions scoped independently to the
English and Hindi message objects, so unrelated future references elsewhere in
`i18n.ts` do not affect parity.

These corrections were source-authored and source-inspected only. Python, imports,
collection, compilation, pytest, SQL, Node, formatting, lint, mypy, typecheck, Git,
network, credentials, devices, and runtime remain **NOT RUN**. No behavioral RED,
GREEN, production readiness, or Task 2 acceptance is claimed.
