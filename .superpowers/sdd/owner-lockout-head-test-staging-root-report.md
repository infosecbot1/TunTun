# ROOT connected test-staging report — 2026-09-24

## Scope and evidence

Main plan a7e728f0 (6,334 lines) and the current migration737, local-grant224,
head-inventory470, canonical-consumer582 appendices are fully ROOT-read.
Head-inventory independent review3f698ec6 is fully read and accepted for its
narrow scope. Canonical reviewbc19ca20 and retention review8766ca56 are fully
read: both retain one real exact-original fixture-custody hold. New correction
custody89dea07e319/retention6bb215ce405 fully read, with an additional concrete
never-entered readback-bind original correction requested from their author.
No connected production acceptance follows from these reads.

ROOT staged one new test module plus five existing test-file edits:

- test_owner_lockout_migration.py: complete migration appendix Python block;
  equivalent Ruff comparison reversal and formatting only after initial staging.
- test_migrations.py: exact0023/0024/0025/0026 inventories; only listed current-head
  checks change; historical ownership downgrade test now explicitly pins0024.
- test_package_smoke.py: preserve old assets plus0025 and expected0026.
- test_search_status_schema.py: explicit intended four-table/two-index migration
  delta, exact unaffected schema and backup/source preservation retained.
- test_timer_migration.py and test_core_macos_lifecycle.py: one expectedhead each.

All existing beforeimages and exact planned-after strings are preserved in
owner-lockout-head-test-staging-source.json, including prior user work. Initial
sparse apply_patch failed because hunks were out of source order; all five
beforeimages were re-read byte-equal before applying sorted hunks. Two tiny
string-only hunks lost indentation through fuzzy patch matching; restored before
format/testing. No package/Makefile/migration/production file was changed.

## Runtime results (not GREEN acceptance)

Initial source-only selector:384655/session90394/342cbd exit1,
1 expected missing0026 KeyError,1 known LangChain warning,0.59s.
After five-file test staging:824238/session68429/49471b exit1,
4 expected missing0026 graph/package assertions,1 same warning,1.75s.
The initial selector repeats within the second group: **4 distinct REDs, not5**.
No SQL fixture, native authentication, installed data or provider was invoked.
The graph node creates only its private scratch directory/config, not a DB.

The second group was started before polling formatter session61424; that
formatter later returned7df644 exit0 two files reformatted. Thus this report
claims observed expected source-contract RED only, not byte-current runtime
qualification. No semantic formatting difference is inferred: AST verification
22b494 exit0 independently proves every final existing test source matches the
exact planned-after AST and the new module matches its staged plan plus the
specified equivalent comparison reversal. No test is claimed passing.

Final Ruff86ffe5 exit0 (six files); format6195ad exit0 (six already formatted).
Full terminal outputs are in owner-lockout-head-test-staging-terminal.json.
All runtime handles terminal/null; no timeout, kill or manual cleanup.

## Final source identities

a23b545fbbf39441963895de98c7949f805d30dd605baee433ff74e9fe7f6604 storage/test_migrations.py
e115744beb958aad1e2bac4e757ebce007085310684d66453cd86d292b5364cd unit/test_package_smoke.py
4a22f5af8aac453ff75e4be04f9711b30df1fe26dcda686b651938f7fb3b48bf search/test_search_status_schema.py
5e4248f36bfd10745dd593500bed3e805febe0481ace287273adffd418a4b175 timers/test_timer_migration.py
80e0d10953736970cf83da6925a835efc5e9c0e6058a06791ff1b5c3e736b231 deploy/test_core_macos_lifecycle.py
a00caaa13448a1bb8a8184bc4d11abd5f3cb53b565877f429d0c0f03c4df0b90 storage/test_owner_lockout_migration.py

## Next boundary

These staged tests intentionally await0026 and related reviewed package changes.
Native migration gates remain held pending sync connection/engine custody
reconciliation; new module connected() currently retains only paths on close
failure. Do not run those native nodes merely because the source gate executed.
Connected production remains unadopted until already-named consumer/preservation/
row-scope-capacity/rollback/custody gaps close. No isolated schema GREEN may be
called recovery completion. Receipt138 and proof61 accepted evidence unchanged.

