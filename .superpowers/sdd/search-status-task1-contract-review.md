# Task 1B contract review

## Spec Compliance

- ❌ Issues found: the production representation matches the released model boundary, but the required malformed-object transaction/provider-path proof is missing (I1 below). The new boundary tests assert rejection by individual services; the retained harness counters prove historical replay invariance, not malformed-object side-effect invariance.
- ⚠️ Cannot verify from source alone: actual Pydantic union fallback, schema reference behavior, historical cryptographic reopening, and reported test/type-check results. Root owns independent runtime verification. No tests, Python, SQL, or Node were executed for this review.
- ⚠️ Cross-task requirements remain open as intended: real parameter/prepared-intent integration and consume-time authority belong to Task 6; generated schema/OpenAPI/client/fixture coherence belongs to Task 11. This review does not establish feature completion or live readiness.

## Strengths

- `packages/contracts/src/tuntun_contracts/actions.py:662`: one exact attribute guard covers the new scope relationship, including action/scope exact strings, exact UUID target, and positive exact integer revision. The existing validator invokes it, and the always-used wrap serializer invokes it before its handler or exclusions (`:687`). Only the three new profile keys are removed, leaving historical fields to the ordinary handler.
- `packages/contracts/src/tuntun_contracts/actions.py:700`: schema projection copies the changed wrapper/model nodes and removes only the local serialization override. The public hook (`:712`) distinguishes accepted explicit profile input from emitted profile output and requires the complete session relationship. No generic canonicalization or cryptographic change appears in the supplied before-relative diff.
- `tests/contract/search/test_search_contracts.py:830` and `:888`: the hostile matrices exercise construct/copy/mutation, Python/JSON, default and suppressed warnings, direct/flat/nested serialization, and the known-wrong `timer.create` discriminator. Exclusion and deleted-attribute coverage at `:914` checks the critical guard ordering.
- `tests/contract/search/test_search_contracts.py:943`, `:977`, and `:995`: schema tests check closed field sets and definitions, both modes and invocation orders, complete nested payload validation, and the distinct JSON Schema/Pydantic treatment of integral floats.
- `tests/integration/actions/test_search_canonical_compatibility.py:110`: explicit profile defaults are tested against frozen raw draft/proposal bytes, including canonical rejection. The historical codec test at `:269` now expects post-extension encoding to fail rather than weakening the frozen codec. Helper, codec, and oracle hashes match their pinned values.
- `tests/security/test_action_proposal_crypto.py:227` and `tests/security/test_action_provenance.py:179`: actual services establish commitment separation while fixing the other input values. `packages/contracts/src/tuntun_contracts/search.py:340` adds only the citation literal; the unchanged inherited API DTO receives it.

## Issues

### Critical (Must Fix)

- None identified in this source-scoped review.

### Important (Should Fix)

- **I1 — Missing malformed-object transaction/provider proof.** `tests/security/test_action_provenance.py:214` only invokes provenance attachment/lookup and `ActionValidator`; `tests/security/test_action_proposal_crypto.py:253` only invokes crypto sealing. Neither supplies a UoW/provider or asserts write/dispatch counters. The retained integration assertions at `tests/integration/actions/test_search_canonical_compatibility.py:85` concern reopening/restaging/replaying valid historical evidence; their helper starts from the already validated historical draft (`tests/fixtures/search_canonical_compatibility.py:1467`). Consequently those counters do not establish the released requirement that malformed unchecked objects produce no persisted mutation or provider dispatch through the actual synthetic service path. The blueprint explicitly requires that path in its runtime gates, in addition to individual service exceptions. Add a focused regression in the owned integration suite using the existing synthetic harness and real entry point, with malformed unchecked search input, asserted rejection, unchanged stored evidence/write count, and unchanged dispatch count. Keep the frozen helper/codec/oracle unchanged; request root direction if the fixture's interface cannot support this within current ownership. This is missing required evidence, not an observed production side effect.
- **I2 — Duplicate hostile serialization assertion algorithm.** `tests/contract/search/test_search_contracts.py:841` and `:898` repeat the same seven exception/assertion operations for direct, flat, nested, JSON, and canonical serialization. These are the central security regression checks, so separate copies can drift when another serialization path is added. The task-review rubric explicitly treats verbatim logic-block duplication as an Important maintainability issue. Consolidate the common checks in one narrowly named test helper, or combine the seed/update parameterization into one test, retaining the full construction/mode/warnings matrices. The blueprint requires those checks but does not require their duplication.

### Minor (Nice to Have)

- **M1 — Reported acceptance output remains noisy.** `.superpowers/sdd/search-status-task1-contract-report.md:96` records a `LangChainPendingDeprecationWarning`, and `:131` records the existing mypy unused-section note. These are reported baseline/tooling observations, not independently reproduced regressions. Track them in the final gate ledger; any fix to third-party configuration belongs outside this narrow model patch and should not weaken these tests.

## Focused Checks and Limits

- Reviewed the complete supplied before-relative diff, recovering only the tool-truncated middle segment. Comparison is against the preserved dirty baseline, not HEAD. The read-only HEAD check returned `f779ee813929fdcf142d4adc681d2704c83f3a09`; no Git write occurred.
- Verified input SHA-256 values: brief `4a1b985878ff3d21b54240ed5e00116a1fc756b1f3306307ddce04ae520d159e`; author report `8ffad9010aa77664d95751cc0e53872a6313677d95f3216671e850bfdfaea2f8`; diff `2454e5056d5f1c710cb0bab3808f4b77eb0821589bf2da85086c12701f7dec0a`.
- Named risk: accidental historical evidence replacement. Hash checks confirm helper `53d564577b76834db16a9925cf638e5d60a7404b8ea6f76095402922ce857995`, codec `61f6330ddcec5f374f4eb31579582863ff99ded3f23bc123c66cca57851996e7`, and oracle `750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e`. This checks immutability against the release, not the historical capture procedure itself.
- Named risk: new field strictness depends on inherited configuration. Checked unchanged `packages/contracts/src/tuntun_contracts/base.py:85`: strict/frozen/extra-forbid configuration and JSON field strict validation remain in place. Exact session types are additionally enforced by the changed guard.
- Named risk: inherited API status might shadow the contract literal. Checked unchanged `apps/core/src/tuntun_core/api/search_dtos.py:17`; it inherits the contract and overrides only `mode`.
- Named risk: existing harness could already supply I1's missing malformed-path proof. Focused name/counter searches and the historical replay implementation at `tests/fixtures/search_canonical_compatibility.py:1467` show the relevant counters belong to valid historical replay. Read the retained integration test at `tests/integration/actions/test_search_canonical_compatibility.py:85` because the supplied hunk cuts into its closing assertions. No broad source crawl or helper modification occurred.
- The report's 484-pass result, opt-in capture skip, lint/format/type-check results, TDD timing, and full production-source immutability inventory remain controller verification items. This review does not independently certify those execution claims.

## Assessment

**Task quality: Needs fixes.**

The production change is small, model-local, and consistent with the specified canonical representation and schema constraints. Acceptance is blocked by the missing required service-path regression and the duplicated central assertion block; no production defect or historical byte change was demonstrated by this source review.
