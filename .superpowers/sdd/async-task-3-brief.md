### Task 3: Connect async callers and production CLI ownership

**Files:** Modify scripts/approve_p1r0.py, scripts/assemble_release.py, scripts/release_gate.py; extend tests/acceptance/test_p1r0_approval.py, tests/release/test_candidate_assembly.py, tests/release/test_release_gate.py; add focused tests/acceptance/test_release_async_callers.py if needed.

**Interfaces:**
- Consumes Task2 async helper/group and composition async factory/aclose/read-only receipt verifier.
- approve_p1r0 awaits async helper over exact raw inputs before request/approval/consume/signing.
- Assembly/publication default evidence resolver selects async helper; injected sync/async verifier support remains.
- CLI approval setup/use/cleanup runs inside one async scope, synchronous outer command only asyncio.run plus output write after successful scope.
- Assembly context builder becomes async, cleanup callback is async; both setup failure and command terminal cleanup use drain. Preserve primary operation errors with cleanup failures retained.
- Publication driver parses candidate version/commit using existing validated parser, composes exact async evidence group and read-only receipt verifier; removes object fallbacks, verifies configured schemas/registry where other CLIs do, and always awaits aclose. No actual command/publication run.

- [ ] Write RED default caller/context wiring and cancellation ordering tests, no supplied VerifiedEvidenceSet acceptance. Denied/cancelled evidence must record no owner action/signing/output.
- [ ] Run focused tests to confirm pre-fix failures.
- [ ] Implement minimal caller wiring and cleanup changes; keep frozen descriptors and temp snapshots open until non-abandoning helper returns.
- [ ] Test setup failure, success, verification failure, repeated cancellation and cleanup failure on each real driver scope using synthetic dependencies; default raw-gate plus real persisted SQL tests from Task2 establish actual boundary.
- [ ] Run all release/P1R0/assembly/publication focused tests plus lint/format/compile. No actual CLI release operation.

### Final verification

- [ ] Independently review each task diff against before copies, not HEAD (pre-existing dirty work).
- [ ] Run combined release evidence, receipt, family, latency, assembly/publication and storage tests; check typed modules where feasible and explicitly compare existing mypy baseline.
- [ ] Recheck prior dirty hashes, HEAD/index and final changed-file hashes; record only authorized deltas.
- [ ] Update recovery handoff and progress with results and remaining broader project gates. No whole-project completion claim.
