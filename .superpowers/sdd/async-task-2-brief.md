### Task 2: Owned async evidence graph and truthful composition cleanup

**Files:** Create scripts/release_evidence_async.py and tests/integration/storage/test_release_evidence_async_lifetime.py; modify scripts/release_ceremony_composition.py and scripts/approve_latency_deviation.py; extend tests/acceptance/test_release_ceremony_family_actions.py only as necessary.

**Interfaces:**
- Consumes Task1 SerialWorker/drain.
- Produces AsyncEvidenceVerification with worker-owned lazy fresh graph construction and `async verify(paths, schemas, registry, version, commit, now) -> VerifiedEvidenceSet`, `close()`, `async aclose()`.
- Produces `async verify_evidence_set_async(paths, schemas, registry, version, commit, now, dependencies: AsyncEvidenceVerification) -> VerifiedEvidenceSet` with exact owner-group validation, dispatches existing sync gate over raw evidence.
- Composition `async_release_verification_dependencies(current_candidate=..., now=...)` returns registered group. Construct a fresh child composition on group's worker from existing trusted config/raw; child owns only evidence resources, closed on same worker. Do not transfer already-created graphs.
- Composition `p1r0_receipt_verifier(current_candidate=...)` builds read-only persisted verifier, no approval flow/passkey file.
- Composition `async aclose()` first drains groups and persisted verifier close, then closes remaining runtimes on this caller loop; sync close preserves guard and complete cleanup attempts.
- _ReleaseRuntime.aclose must not swallow wrong-loop errors or mark/dispose an open factory. Verifier-owned factories closed elsewhere allow engine disposal only once proven closed. Shared _ProductionReleaseActionFlow closes its runtime on execution loop in finally, covering P1R0 and synchronous family review; preserve primary exception/cancellation. Unused flow runtimes are closed by composition.
- Latency close guarantees Runner.close on dependency shutdown failure and async close is non-abandoning; owned graph serializes latency use.

- [ ] Add RED real signed family + SQLCipher tests based on diagnostic: async helper succeeds with two children and repeated fresh reads, mutation revokes later verification, sync accepted guards still hold. Reject plain borrowed dependencies before work.
- [ ] Add owner-loop and all-resources cleanup RED tests: success, malformed evidence, construction partial failure, repeated cancellation in held read/close, wrong-loop runtime doesn't dispose/lie, cleanup failure does not skip remaining resources.
- [ ] Run focused new tests to capture defects before production edits.
- [ ] Implement group and composition lifecycle according to interfaces. Registration precedes lazy construction; partial construction stays owned until cleanup. Group rejects calls after sealing close.
- [ ] Run new tests plus accepted family runtime and composition tests, latency approval tests; lint/format/compile. Report exact evidence and limitations.

