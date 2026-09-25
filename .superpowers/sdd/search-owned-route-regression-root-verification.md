# Owned route regression checkpoint — root verification

2026-09-23. Tests-only first RED checkpoint accepted. The owned route repair,
its deeper fault paths and full Phase 1 remain unimplemented/unverified here.

## Scope and review

Root fully read the adopted spec, positive479-line and fault511-line preparation,
then wrote/self-reviewed the complete tests-only plan and exact task brief.
The previous ETA answer was status-only/no progress; this continuation changed
the authoritative test sources and obtained new native evidence.

Fresh writer spawn hit the actual thread limit, so the available source-preparer
phase1_eta_check implemented the two-file regression checkpoint under exclusive
runtime ownership. It returned an explicit all-terminal handback. Root read the
full report and all915 lines of the before-relative diff, including separately
retrieving truncated display sections. No production/fixture changes occurred.

Fresh independent reviewer owned_route_regression_review returned spec COMPLIANT
and quality APPROVED FOR FIRST RED CHECKPOINT, no Critical/Important findings.
It inspected unchanged handoff producer-quiescence/join code for the named test
lifetime concern, without running/importing anything. The inherited LangChain
deprecation is a Minor maintenance finding, not discarded or suppressed.

Reviewer indirect-evidence items resolved narrowly: root inspected the unchanged
real signed `_real_route` producer and `_snapshot_in_uow`, which enumerates every
non-sqlite application table/column with deterministic ordering. Fresh native
execution below exercised actual signed setup, strict baseline selection and
the four unchanged persistence cases. This does NOT validate fault paths beyond
the missing-method assertion.

## Fresh root verification

After handback, root alone ran:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

7cd0e5/session90920/935e3b: terminal exit1, **7 failed, 4 passed, 1 warning,
5.43s**. Every failure is `mandatory owned route lifecycle is missing`, at
persistence:587 or entry-fault:130, before any new cleanup task or fault hook.
No collection failure, timeout or unexpected failure is claimed as RED evidence.

Root Ruff check18d143 exit0; format-check2d91b0 exit0, two files already formatted.
All root handles are terminal. Root owns source/runtime again.

## Frozen checkpoint artifacts

```text
00b437d19205864c1befdcee31925c1f680317bdb82185596ac0b07ddf6ecf2f  tests/integration/search/test_search_route_persistence.py
f1ed352f0241e7a256cd749c17bbd9907b94ddeed2c6480189f94b4ba73d9685  tests/integration/search/test_search_owned_route_entry_faults.py
3ac51b64cdcff6e991eab372c82418dd6ffffecc1847f4a3ae6cf18ea2864c82  .superpowers/sdd/search-owned-route-regression-task-1.diff
a95bdfef738ca09a09651e62f2580f367b0b34cd49f88a9368c9bf3e0c5fce6d  .superpowers/sdd/search-owned-route-regression-task-1-report.md
1a8239e5a1fee43f7d76973db33e64ee097b45cfecf64f88ecf37eabd1582b1d  .superpowers/sdd/search-owned-route-regression-task-1-brief.md
```

Before-image remains in `search-owned-route-regression-before/`. Preserve it and
the RED tests during production integration. Do not redispatch this checkpoint
or confuse seven initial failures with executed fault-path coverage.

## Next required work

Assemble/root-self-review the full bridge/repository/shell/interface code plan
with remaining genuine authority/empty/preserved/rollback/delivery/ack tests,
then release one production/test writer for GREEN. SQL/old-helper guard tests
are being prepared source-only by original_release_implementation. Full native
entry outcomes, exact cursor revisions, actual owner retention, rollback and
no external side effects must then pass, followed by independent review and root
verification. All major design/Git/network/install/provider/Reachy/VPN holds and
the full Phase 1 objective remain unchanged.
