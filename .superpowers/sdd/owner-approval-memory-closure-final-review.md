# Memory closure — final twelve-path rereview

Date: 2026-09-22

Scope: bounded independent rereview of the cascade-retry correction and final
author report. The previously approved production-five review remains controlling;
those unchanged files and the other eleven unchanged packet paths were not
re-reviewed.

Inputs:

- controlling implementation brief and full release;
- prior integration-test review, SHA-256
  `51a6de7df61d183cd89d44070ed3059caf2332bffb02d262eb9256b1b053fefc`;
- final appended author report, SHA-256
  `f43012a942465ee47bb690facf1b57dfa78c9a61bcd2d483eab151d0257e35a0`;
- retry delta, SHA-256
  `b778799eac7412068422534af8df4d04f22da158eb1933bd7f4f4bbd0e48f636`;
- reconstructed retry baseline `40696426fbf1ab803b7cf8b5f78c3d5483efc0ec06110c1577643df95a6967eb`
  and final profile-test hash
  `5d4121d9eeb7e6c49c8ea78144355d2ec9a206460abc51d8abb86ed03f19216f`.

No tests, imports, SQL, mypy, Git, network, source edit, or test edit was performed
for this rereview.

## Verdicts

- **Spec compliance: Approved.** The prior single Important finding is resolved.
- **Code/test quality: Approved with one Minor reporting correction.** The narrow
  change reuses the scenario's actual identity container, owns factory cleanup,
  authenticates all relevant first slots, and proves replay byte stability without
  weakening the fixture or production API.
- **Runtime acceptance: Author evidence complete; root fresh acceptance pending.**
  This review validates the report and source shape but does not independently rerun
  the recorded commands.

## Findings

### Critical

None.

### Important

None.

### Minor

1. **The final report abbreviates both exact-twelve Ruff commands.** At
   `owner-approval-memory-closure-report.md:523-526`, the command bodies use
   `<the explicit exact twelve paths>` rather than recording the literal command
   lines, although the brief requires every full command to be recorded. The path
   set is unambiguous from the controlling manifest and the report records both
   outputs, terminal chunks, final hashes, and caller inventory, so this is a
   traceability/documentation issue rather than a test or implementation gap.
   Expand those two command lines to the literal twelve paths in the final handoff.

## Prior I1 resolution

The new test at `tests/integration/data_lifecycle/test_export_delete.py:5912-5980`
constructs the real `SqlProfileDataDestroyer` with the existing scenario's
`identity.subject_revocation_cascade`, then invokes the same destroyer twice:

1. the active-profile call takes the cascade normal route and records authenticated
   `subject_revoked` closures for the real inventory action, real pending memory,
   and actual deletion proposal;
2. the second call observes the canonical `(active=0, version=4, revoked_at=now)`
   state and takes the cascade tombstone/retry route;
3. the returned receipt and the complete sealed event-row mapping are byte-identical
   across the retry.

This complements the already reviewed noncascade normal/retry and cascade normal
coverage, so all four helper-call routes are now exercised. Because the helper's
closure dependency is mandatory, entering the cascade retry call also proves that
the route supplies the writer; preserving the existing signed rows proves the
required first-slot behavior.

The scenario change at `test_export_delete.py:2277` returns the already-created
identity container instead of constructing a second container. This is the smallest
correct fixture repair for the duplicate commit-signal registration failure. The two
existing consumers are mechanically migrated with unused `_identity` bindings at
lines 5995 and 6091, with no behavioral change.

## Final report assessment

The appended report adequately records:

- genuine consent and profile behavioral REDs, while explicitly excluding two
  fixture failures from RED evidence (`owner-approval-memory-closure-report.md:361-395`);
- the retry fixture failure, its minimal identity-container repair, focused GREEN,
  and the complete six-case changed profile matrix (`:461-466`);
- all four required pytest gates, strict seven-source mypy, exact-twelve Ruff and
  format check results, terminal handles, and inherited warning disposition
  (`:468-539`), subject to the Minor command-text issue above;
- the exact twelve final hashes and final constructor/helper inventory (`:541-571`);
- synthetic-auth, private-test-database, no-policy/schema/API expansion, and
  no-live-operation qualifications (`:573-587`).

The report's final profile/overview gate is explicitly post-retry and reports
`123 passed`; the companion gate is explicitly production-unchanged after its run.
No pre-fix gate is substituted for final-byte evidence.

## Remaining unverified

- Root's concurrently running fresh acceptance is not covered by this read-only
  rereview and remains the final release gate.
- Command outputs, warning counts, and handle terminal states are author-reported;
  they were not independently rerun here.
- This rereview does not broaden approval to reader work, unrelated mutable tests,
  live systems, or any path outside the closure twelve.
