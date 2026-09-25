# Search Status persistence — source preparation checkpoint

2026-09-23. Initial legacy install/read test source is prepared and frozen for
the later coordinated Task 3 runtime owner. This is not test PASS/RED evidence,
production readiness, migration release, or Task 3 acceptance.

- Test `tests/integration/search/test_search_status_persistence.py`:
  `00f544fd51a65ae056a9667879fd6aca995ea57ec5ca3d806ab1bec333142993`.
- Preparation report `search-status-task3-persistence-test-preparation-report.md`:
  `9f126279682f05ec7c33d2da257fdc6fab33cc60b9bfd3ab8be85959cc91b8eb`.
- Governing design remains `b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`.

Root read the entire final test in chunks68809b/434a61/d2a995/c65b78, the full
report7d8d00 and brief f30b52, inspected its actual budget fixtures0cbee7, and
rechecked all four source/design/predecessor hashesb9b4ad. The previous
CursorResult boundary defect is corrected: `_mutate` now runs the operation in
a synchronous callback returning None. The 257-route case now records executed
SQL statement/parameter traces to check bounded keyset queries and the actual
256th-key cursor, in addition to partial-install rollback and total coverage.
These trace assertions have not been executed.

The source contains 11 functions/13 parameterized cases for genuine predecessor
SQLCipher chains, coverage, exact source evidence, household/issue ordering,
malformed and orphan sources, accounting absence, and page-boundary rollback.
The new repository module and migration remain absent, so missing-import or
migration errors must not be relabeled as behavioral RED. The later runtime owner
must verify all producer fixtures, then observe intended repository assertion
failures before implementing the remaining behavior. New-operation writers,
ownership permits, cleanup/recovery and producer/consumer integration remain
required separately; no Task 3 completion checkbox is changed.

Accounting implementation retains sole Python/SQL runtime under its own brief.
Do not collect the entire search directory while its future-dependency test is
not released; accounting gates continue to name the actual affected modules.
