# Independent pure-record test staging review

2026-09-24. Source-only bounded actual-source review. No Python/imports, runtime, test collection/execution, lint, Git, network, native operations or production edits. Only this review artifact is authored.

## Disposition

**Accept the two staged pure-test sources as matching the accepted recipe; no P1/P2 found.** This is test-source staging acceptance only. The production records module remains absent, so no successful import, collection, behavioral RED/GREEN or implementation readiness is claimed. ROOT owns those later gates.

## Exact identities and comparison

| Source/artifact | SHA-256 |
| --- | --- |
| `tests/unit/auth/test_owner_lockout_records.py` (248 lines) | `68a660c7da98371b110f835275492bca4ae06a964c80e341c920fad5f4517587` |
| `tests/unit/auth/test_owner_lockout_record_links.py` (435 lines) | `bca2943ec08fdf1c78031697eb0a42aebe3fa32e43d6201adf61185955ff03f9` |
| `owner-lockout-record-tests-staging-source.json` | `7de2a7b0ac7eb2722796fde325c6d1ac97f5feff3e318a7f63eefb956f1bae29` |
| Accepted appendix | `149507aa2f013cd09cb7586816b73f3ae7dcf9388d6263332887a375fde5e9a5` |
| Frozen main plan | `a7e728f05258bc6acd72e1dfbde9088e5c4732a5cf3aca70c87b91980f85c5da` |
| Package model preformat source | `fae9880b11f83bb403a7c569dcfdbc83bf5e219fc501be02605a5063b272f313` |
| Package linkage preformat source | `165b96cab0a61aeb4a251da290c85a73eca3053814ddf24a895374f1005150f2` |

Read both staged files in full and the complete preformat-to-current diffs. Independently extracted the accepted appendix's Task 2 module as a text stream; `cmp` confirms exact equality with package `linksUnformatted`. Independently extracted the frozen main strict-record block (lines 2248–2430), applied only the specified two-line `_strict_reservation` helper substitution in a read-only text stream, and confirmed exact equality with the corresponding package model body. The package's prepended imports and `_record_proof_scope` match the accepted Task 1 recipe.

The actual staged differences from those preformat strings are import consolidation/order and formatting only. No assertion, expected error, fixture value, branch, parameter set, algorithm bound or helper call changed. ROOT separately reports AST `efdf8d` exit 0 for import equivalence/non-import equality; the package records Ruff `5dbc76` and formatter `e0fbe3` exit 0. These are ROOT's static results, not reviewer execution or behavioral test results.

## Required preservation checks

- `_strict_reservation` now calls the included `_record_proof_scope`, sets the exact authored UTC instant, and no longer references `_finish_proof_case`. The helper constructs a real deterministic P-256 public point/canonical JWK and the accepted `OwnerLockoutProofScope`; it supplies data only and adds no proof-verifier test.
- The five model test functions and their original parametrizations are intact: six strict-version cases plus one each for invalid curve, canonical generation bound, frozen counts/scope and finite receipt capacity = **10 cases**. The capacity search remains bounded to 13 probes with the same positive/next-set negative and zero synthetic factor-callback oracle.
- The linkage module imports only `_strict_candidate` and `_strict_reservation` from the model test module; it does not import or duplicate that module's test functions. Real synthetic commitment construction, the complete positive aggregate, authentic row sealing, exact parser calls and per-case positive controls are unchanged.
- Linkage collection remains **30 cases**: 1 positive + 9 row MAC/key/projection + 5 phase + 8 snapshot + 7 receipt. The staged expiry branch includes the accepted repaired candidate reservation commitment, asserts its serialized value, and establishes `verified_at < changed reservation expiry < candidate expiry` before retaining the exact candidate-link failure oracle. The earlier masking defect has not returned.
- The separate accepted proof sources are independently rehashed unchanged: `tests/unit/auth/test_owner_lockout_proof.py` is `ad48603adb0874e56088efc8cea6d2a146b21cba4b83c973b3a1e7d0323f5ea0`; production `owner_lockout_proof.py` is `47e68933620829a4d0629b26ac0130261c1a94d86fa506f4cdae8d88a5093ff9`. No obsolete six-case proof block or proof helper is copied into these files. The existing 53 proof cases are preserved as a separate dependency, not counted as new work or rerun here.
- Neither staged file imports the native lockout fixture, constructs a UoW/factory/SQLCipher connection, or adds a pytest plugin/async fixture. No native capacity/overflow tests or Task 5 production preflight are silently staged by these two pure files.

The source-derived expectation is **40 pure cases**, not an observed collection result. Missing records implementation is an explicit prerequisite, not a meaningful negative test result. This review adds no matrix and supplies no native custody, SQL migration, connected writer, replacement-login qualification, installed-operation or full-goal acceptance claim.
