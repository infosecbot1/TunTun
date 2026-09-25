# Independent review: owner-lockout head test staging

Date: 2026-09-24. Verdict: **accept the six-file test-only staging; no new P1/P2 finding in that boundary.** This is not native execution authorization, migration acceptance, or connected recovery acceptance.

## Scope and method

Read the complete head-inventory plan and original migration appendix, ROOT report, saved terminal evidence, five existing-file beforeimage-to-planned-after differences, and planned-after-to-current-source differences. Compared the new module's saved unformatted source to the original appendix's complete Python block: identical apart from the extra trailing newline emitted by the JSON extraction. Inspected the final formatting differences, including the equivalent `LEGACY_TRIGGERS <= before["triggers"].keys()` reversal. Read current fixture/custody and search preservation bodies. No Python, imports, project runtime, tests, lint, Git, network, or production writes were performed by this reviewer.

Inputs independently hashed:

- ROOT report: `34bb8cac377e2e16fc9da475ea186a3fa4fb304e82ff1ba505663b84b1590518`.
- Beforeimages/planned-source package: `70f499f4755c88741bc41a086189688dfece4e32f55bf4b938faa0cfadcdec25`.
- Terminal evidence: `d28283c6556646927dbf2332030a5fc6d38a1fa0a84a690649d3c47f7515f2da`.
- Head-inventory plan: `51ef1d9f966ffb53911957be3549a5188e3105041e998ab41db7453f3f82e518`.
- Original migration appendix: `23ffb875dafa4dc955a27530ee9d8087efa18576ad0c60d5c62784f9e022e856`.

## Spec and quality assessment

1. Historical and moving-head expectations remain distinct. The exact 0023/0024/0025 inventories are retained, with 0026 adding six tables and seven triggers. The ownership downgrade test now explicitly upgrades to 0024, so its historical refusal assertion is not silently reinterpreted as a lockout downgrade. The explicit 0023 atomic downgrade test retains its own inventory. Search's `_HEAD` and `_PREVIOUS` remain historical; only `_CURRENT_HEAD` advances. Timer/deploy each change their one current-head expectation.
2. Existing package asset assertions survive. Additional assertions require both the already-present search 0025 prerequisite and the proposed 0026 package/Makefile contract. No migration, package configuration, Makefile, or production edit is included in the reviewed six-file delta. The staged assertions are intentionally RED against the current 0025 head.
3. Search preservation is narrowed only around intended DDL: three retirement-marker tables and the rebuilt challenge table/two explicit indexes. The test still compares unaffected `sqlite_master` SQL exactly, all prior rows/columns, foreign keys and index semantics; checks nullable NULL marker additions; checks all added table names, sidecar objects and empty lockout/search state; and verifies the backup's exact pre-upgrade schema/source rows/revision. This is not a blanket schema exclusion or a removal of the prior source/backup oracles.
4. The new module faithfully stages the original finite schema appendix. Its synthetic records exercise SQL shape, null-safe challenge purpose restrictions, run state groups, uniqueness/FKs, evidence immutability/deletability, retirement markers, legacy preservation, safe downgrade/re-upgrade, ten evidence/marker downgrade refusals, invalid-owner atomic refusal, and package/graph assertions. It does not mislabel synthetic HMAC/JSON payloads as authenticated recovery evidence. Required parent evidence in downgrade cases is explicit; those cases do not claim isolated coverage of every refusal expression branch.
5. The five existing-file beforeimages are the preservation baseline, not a clean-branch assumption. Their complete saved differences are confined to the reviewed head/inventory/package and preservation changes. Final differences from those planned strings are formatting and equivalent adjacent-literal folding. Current-source hashes match the recorded final identities below; no unrelated semantic change is evident within these six files. This is not a Git-wide assertion about concurrent work outside scope.

## Evidence interpretation

Read ROOT's full saved outputs. The initial source selector and later four-selector group show **four distinct expected REDs**, not five: missing 0026 revision, missing 0026 wheel mapping, storage graph still at 0025, and deploy graph still at 0025. These are source/package failures, not native SQL behavior results or environment failures. The graph selector's scratch directory/config creation does not open the native database fixture.

The four-selector group began while the formatter handle was not yet polled. ROOT correctly discloses that fact and does not claim byte-current runtime qualification. Supplied final AST output `22b494` reports all five existing files equivalent to the exact planned-after AST and the new module equivalent to its staged source plus the specified set-comparison reversal; supplied Ruff `86ffe5` and format `6195ad` outputs have exit 0. These are inspected ROOT evidence, not reviewer reruns. Final file identities were freshly checked by this reviewer. No test GREEN or native validation is inferred from lint/AST results.

## Explicit retained hold

The new module's `connected()` retains a path in `UNCLOSED` if `db.close()` raises, but does not itself retain/prove the actual failed native original; its `finally` can also replace a body primary with a close error. `previous_path` cannot independently prove cleanup of migration-created originals/engines. This already-identified custody problem is accurately held in ROOT's report, not solved by this test staging. **Native migration selectors remain unreleased** until the separately reviewed synchronous original/engine custody and primary-preservation correction is applied. Do not turn a source-only staging approval into permission to exercise those fixtures.

No additional test matrix or policy expansion is required for this narrow source verdict. Connected writer/consumer, preservation, rollback/capacity and custody acceptance remain separate pending boundaries; no isolated schema result would establish recovery completion.

## Current reviewed source identities

| File (under `tests/`) | SHA-256 |
| --- | --- |
| `integration/storage/test_owner_lockout_migration.py` | `a00caaa13448a1bb8a8184bc4d11abd5f3cb53b565877f429d0c0f03c4df0b90` |
| `integration/storage/test_migrations.py` | `a23b545fbbf39441963895de98c7949f805d30dd605baee433ff74e9fe7f6604` |
| `unit/test_package_smoke.py` | `e115744beb958aad1e2bac4e757ebce007085310684d66453cd86d292b5364cd` |
| `integration/search/test_search_status_schema.py` | `4a22f5af8aac453ff75e4be04f9711b30df1fe26dcda686b651938f7fb3b48bf` |
| `integration/timers/test_timer_migration.py` | `5e4248f36bfd10745dd593500bed3e805febe0481ace287273adffd418a4b175` |
| `integration/deploy/test_core_macos_lifecycle.py` | `80e0d10953736970cf83da6925a835efc5e9c0e6058a06791ff1b5c3e736b231` |
