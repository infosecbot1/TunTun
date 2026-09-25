# Owner-lockout connected test staging — ROOT

2026-09-24. Main frozen plan a7e728f0 (6,334 lines) is now fully read, as are
migration737/local-grant224/head-inventory470 appendices and adoption3a1a0914.
This stages connected acceptance tests; it does not approve the connected
production integration or claim Tasks1–3 complete.

## Released now

- New tests/integration/storage/test_owner_lockout_migration.py copied exactly
  from the fully read migration appendix's complete Python block.
- ROOT may execute only its source/package graph assertion
  test_single_source_head_package_mapping_and_makefile_assertions, under the
  existing bounded180s / disk512MiB / no-bytecode/no-cache / unique scratch
  launcher. No SQL fixtures are selected by this first gate.
- Expected RED: missing0026 revision. Existing0025 predecessor is present.
  This is source-contract RED, not a behavioral recovery or native result.
- Keep raw command results, verify the staged module, source-only independent
  review. No new production source is released from this record.

## Remaining connected gates

ROOT subsequently adopted the head-inventory plan's five test-file edits after
fully reading independent review3f698ec6. Its three source-only graph/package
nodes plus the new migration source selector were executed as finite RED4;
see owner-lockout-head-test-staging-root-report.md (34bb8cac) for exact results,
source preservation/AST proof, formatter timing and final static checks.
No production package/Makefile/migration or native gates were released.

Independent canonical-consumer review bc19ca20 and retention review8766ca56
found exact-original custody gaps in proposed tests. The common fixture repair
is being authored, including original inventory and deletion inhibition.
Head/historical compatibility correction51ef1d9f is under independent review.
Loopback/direct-child-memory cases are being completed in parallel.
Preservation/row-scope-capacity/per-family rollback cases still need bounded
closure from the already adopted matrix. Do not expand that matrix arbitrarily.
Native migration test execution additionally needs exact DB/connection custody
review: current proposed connected() retains only paths after close failure,
and Alembic owns its own engine. No native gate authorized yet.

All existing accepted receipt138 and pure-proof61 evidence remains unchanged.
ROOT alone edits/runs Python; no Git/install/network/native-auth/installedDB/
credentials/listeners/robot/VPN/manual cleanup authority is added.
