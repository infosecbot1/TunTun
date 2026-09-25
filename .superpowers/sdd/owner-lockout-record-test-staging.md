# Pure owner-lockout record tests staged

2026-09-24. ROOT fully read main strict model block2248–2430 and complete record/scope/capacity appendix, including successor149507 expiry correction. Independent reviewa849f775 is fully read: single masking P2 closed, finite source plan accepted. No coherent production/native release is inferred.

ROOT created only these two test files:

- `tests/unit/auth/test_owner_lockout_records.py`: `68a660c7da98371b110f835275492bca4ae06a964c80e341c920fad5f4517587`.
- `tests/unit/auth/test_owner_lockout_record_links.py`: `bca2943ec08fdf1c78031697eb0a42aebe3fa32e43d6201adf61185955ff03f9`.

The first stages exactly the main's ten strict-model cases with the accepted deterministic proof-scope data helper replacing the obsolete shared-proof helper. The second stages exactly the accepted thirty pure row/linkage cases, including the repaired expiry oracle. These are authored/source-derived counts, not executed collection or test results. The independently accepted proof production47e689/testad486 hashes were rechecked unchanged; no obsolete six-proof cases were copied.

Full preformat sources and static outputs are in `owner-lockout-record-tests-staging-source.json`. Imports were consolidated/ordered at the module top and both files formatted. ROOT ASTefdf8d exit0 verifies import equivalence and exact non-import AST preservation; Ruff5dbc76 and formatchecke0fbe3 exit0. This uses only source parsing/lint/format, not module import or test collection. Actual-source review is delegated to owner_lockout_persistence_design.

The proposed production record module is still absent; these tests have not been imported/collected/run. Missing dependencies must not be presented as the behavioral negatives. The SQL boundary module and main fixture amendments are not staged by this step. Native schema/consumer/writer acceptance and the remaining original scope/terminal/readback test bodies remain separate joint Tasks1–3 work.
