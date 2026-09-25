# Task 1B bounded rereview

## Spec Compliance

- ✅ Spec compliant within the released Task 1B boundary: I1's required malformed-object service-path proof is now present, and I2's consolidation preserves both complete hostile-object matrices. The initial review's production-model/schema assessment remains unchanged.
- ⚠️ Runtime outcomes remain independently owned by root. This rereview executed no tests, Python, SQL, or Node and does not independently certify the author's reported 279-pass focused or 485-pass acceptance results.
- ⚠️ Task 6 parameter/prepared-intent integration and consume-time authority, Task 11 generated artifacts/client coherence, and live readiness remain unverified cross-task requirements. Approval here is a source-scoped task gate.

## Strengths and Finding Closure

- **I1 closed.** `tests/integration/actions/test_search_canonical_compatibility.py:240` uses the existing synthetic harness and calls the real `owner.prepare` entry point. Its wrapper delegates to the original mapper before mutating the returned draft's session target, so provenance is genuinely attached before the unchecked attack. It asserts the observed `action_proposal_provenance_mismatch` boundary and compares every proposal/prepared/receipt/approval/grant/claim store plus write, commit, and provider-dispatch counters with the empty baseline.
- The named risk that I1 might fail before reaching the intended boundary was source-checked: the real mapper constructs and attaches the draft at `tests/fixtures/search_canonical_compatibility.py:751`; the harness wires real services at `:1001` and the owner coordinator at `:1088`. `apps/core/src/tuntun_core/api/mutations.py:289` invokes that mapper and stages its result at `:297`. `apps/core/src/tuntun_core/services/actions/proposals.py:394` checks provenance before validation, sealing, or persistence. `apps/core/src/tuntun_core/services/actions/provenance.py:150` canonicalizes the same attached draft and translates serialization `ValueError` into the asserted permission error. No service rejection boundary is mocked.
- The named risk that rollback could erase an accidental provider dispatch was source-checked: `tests/fixtures/search_canonical_compatibility.py:477` deliberately retains `provider_dispatches` during restoration. Its existing positive rollback control at `:544` requires that observation to survive while stored changes roll back. The new test establishes no persistent changes; it does not claim to measure transient writes discarded by rollback. Source ordering also puts the rejecting provenance check before proposal persistence.
- **I2 closed.** `tests/contract/search/test_search_contracts.py:826` now owns all seven serialization rejection assertions in one narrow helper. The two matrix tests at `:855` and `:902` call it with their valid seed and forged draft. Construct/copy/mutation, Python/JSON, default/suppressed warnings, all hostile seed/update combinations, and direct/flat/nested/canonical paths remain intact.
- Production `actions.py` and `search.py`, plus the frozen helper, codec, and oracle, retain the previously reviewed hashes. The correction adds no production or historical-evidence rewrite.

## Issues

### Critical (Must Fix)

- None identified.

### Important (Should Fix)

- None remaining. I1 and I2 are closed by the source changes above.

### Minor (Nice to Have)

- **M1 remains recorded, not suppressed or waived.** `.superpowers/sdd/search-status-task1-contract-report.md:112` still discloses the baseline `LangChainPendingDeprecationWarning`; `:147` discloses the mypy unused-section note. Preserve these in the final gate ledger for broader cleanup/triage. Their origin and runtime output were not independently reproduced by this reviewer; no new warning-related code change appears in the correction.

## Checks and Limits

- Preserved the first review unchanged: SHA-256 `d811cb96d03fb8b791f1a97b01ca382ca039d867036ab029aa6cc12e8a473134`.
- Verified refreshed report SHA-256 `913abb7784e6bcfc06931ffc2d5c647d1d07bd78ff518944ce54b0bfe17a973a` and before-relative diff SHA-256 `be807c1f9129ac7a0fee7c3e3dbb32c5a1c2abc422cce8e0b1c033af3110b125`. Inspected their correction sections; the first review remains the assessment of unchanged portions against the preserved pre-task dirty baseline.
- Verified amended contract-test SHA-256 `4988472e05268e7b5a5b755b9d8ccb2d35519242e71da3d887a5ccd7ab247066` and integration-test SHA-256 `a9a6e3cfb00114798ce5c592075ad7fd486037551941d97d62698cc8ef2678de`.
- Verified unchanged production hashes `9cd980c09b8a9f6e85595631b73e4b50160b627266465a65e9e6271c0d7c7d6f` (actions) and `9ede8a9a785d6b736bd18dcc53f657fb70c7d8876071192face52ef0bae8bd07` (search); frozen helper `53d564577b76834db16a9925cf638e5d60a7404b8ea6f76095402922ce857995`, codec `61f6330ddcec5f374f4eb31579582863ff99ded3f23bc123c66cca57851996e7`, and oracle `750e20afcc959f2373e6dd068e441169a8be0cd82aa8aececf8b7842c073e14e` also match.
- Only this rereview artifact was written. No source/test/helper/oracle edit, additional reviewer, package/generated/external write, Git write, or runtime execution occurred.

## Assessment

**Task quality: Approved.**

Both blocking findings are resolved without widening the production boundary or weakening the frozen historical proof. No new Critical or Important issue was found; the existing Minor output-noise item and cross-task/runtime limits remain explicit.
