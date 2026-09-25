# Child-memory production registration test oracle

This is a bounded Task1 integration correction, not a change to the accepted
child-memory design. Work in the live-cloud-production-composition worktree.

## Requirements

The real production action registry must include the implemented local provider
for exactly `memory.approve`, `memory.edit_approve`, and `memory.reject`, in
addition to the existing backup, lifecycle and timer providers. Preserve an exact
registry set assertion; do not relax it to a subset or remove production registration.
The primary production wiring test must verify that these names resolve to the
real MemoryLocalActionProvider sharing the composed proposal service and receipt
repository. Inspect its actual attributes before choosing assertions.

Root reproduced an existing failure in
tests/integration/identity/test_production_container_wiring.py:
test_production_container_exposes_action_memory_runtime_and_facades, line1196.
Actual registry differs from PRODUCTION_ACTION_PROVIDER_NAMES only by the three
required names above. The constant is also used by another test at line1286.
Trace those two assertions and production registration to confirm root cause.

## Ownership and boundaries

Only edit tests/integration/identity/test_production_container_wiring.py and the
report below. Production implementation is frozen under independent component
reviews. If you find a real source defect, report before editing outside ownership.
Preserve all existing dirty changes. No Git writes, installs, network, real systems,
listeners, service/browser subprocess tests, credentials, robot or VPN operations.
Local in-process tests with synthetic private SQLCipher fixtures are permitted.
Use apply_patch. No commits.

## Verification and report

Observe focused existing RED, make the minimal exact oracle correction, and run
the entire tests/integration/identity/test_production_container_wiring.py file.
Run Ruff check/format for that file; record pre-existing warnings accurately.
Write .superpowers/sdd/child-memory-wiring-oracle-report.md with root cause,
changed assertions, exact commands and results, RED/GREEN, and concerns. Freeze
the file and return DONE/DONE_WITH_CONCERNS plus report path, concise test summary
and no-commit statement. Root will package and independently review the change.
