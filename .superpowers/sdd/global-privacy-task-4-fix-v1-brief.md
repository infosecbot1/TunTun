# Global Privacy Task4 — review fix brief

Read task-4-review-v1 fully. Root verified I1 against the two new global gate tests
and retained-child finally; root verified I2's repeated three fixture implementations.
Both are accepted for a bounded correction. No production worker defect is claimed.

## Authorized ownership

Existing Task4 five paths remain owned. Also create ONLY
tests/fixtures/privacy_worker_boundary.py as shared worker-test support, and append
fix evidence to task-4-report.md. A scratch cleanup diagnostic may be added only
as .superpowers/sdd/global_privacy_worker_cleanup_probe.py if needed for the RED.
Do not edit Task1 native support or other owners' files. Root updated the plan/
brief for this small internal test-only refactor under user preauthorization.

## I1

- The stale-native and concurrent global tests need try/finally from immediately
  after exact task creation. Always release their gates and gather every exact
  reconciliation/worker-owned descendant handle, even on early assertion failure.
- The timed-out-child test must initialize its saved old task handle and explicitly
  gather it and exact remaining owned handles after release. sleep(0) is not a join.
- Preserve substantive assertions. Add/run a bounded failure-path cleanup witness
  against pre-fix tests to demonstrate the missed cleanup, then unchanged GREEN
  after correction. A scratch probe that invokes the actual tests, injects an early
  failure after the gate is reached, retains exact created/owned handles and checks
  them is acceptable. It must itself release/join all leaked handles in finally,
  even in RED. No OS task/process discovery. Do not label preexisting GREEN as RED.

## I2

- Move the substantively shared scope dataclass/boundary checks from e2e interrupt,
  audit replay and state-boundary fixtures into the new explicitly worker-only
  fixture module. Keep no concrete production coverage claim.
- One exact shared scope type and implementation; require selected CLOSED
  observation/current epoch/deadline as the existing strict matching fixtures do.
  The specialized unit boundary's producer/health/issued-scope controls may remain
  specialized; do not overgeneralize production or add compatibility aliases.
- Preserve scope-free audit methods and required transport/budget scope keywords.
- This is a behavior-preserving fixture factoring except aligning the already
  selected closed-scope check. Record honest first-GREEN refactor evidence.

## Remaining cannot-verify item

Strengthen the existing old-job/current-closure unit witness to explicitly create
distinct old/current process epochs, use the original durable job/effect identities,
and assert the issued scope observes the NEW epoch. The row has no persisted epoch:
do not invent missing lineage or numerically reject the old job generation.

## Verification/report

Run focused cleanup/global/old-job selectors after edits, then the full three owned
modules plus test_state_boundary_failures.py -k privacy_ack, Ruff/format all6owned
Python files and strict mypy production worker. Append actual commands, warnings,
RED/GREEN/caveats, final6hashes, self-review and all live/terminal handles to the
existing report. Freeze files. Root generates v2 packet and obtains re-review.
No Git writes, network/install/live actions or OS process listing/killing.

