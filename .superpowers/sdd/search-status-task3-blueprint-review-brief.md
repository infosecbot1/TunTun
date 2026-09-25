# Task 3 persistence blueprint — bounded independent design review

2026-09-22. Review only; no source, migration or runtime release.
Worktree: /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition

Read the complete search-status-task3-repository-blueprint.md, SHA256
711e2bae583a2dbbc32881647144d3a84d02bc469bc2d1034970dbf1b25c0479.
Root fully read all four parts in1c3c87,224970,5dd596,661bb1.
Read its original task brief and referenced governing design requirements relevant
to Task3; do not read the whole accumulated project history. The separate settled
lifecycle adjudication final supplement (8d772c77) is root-adopted existing-policy
interpretation: ordinary consumed/settled receipt source survives close/revocation;
profile deletion removes exact target-linked non-audit dependents, preserves audit
and accounting retention, and proves managed-backup absence. No new retention
period or tombstone policy was selected.

Assess whether the proposed concrete schema, immutable evidence, install/selection,
sequence/CAS, source-verification, atomic writer hooks and readiness/recovery seams
can fulfill the COMPLETE Task3 requirements without a later redesign. Distinguish
real pending GateB audit authority from an avoidable design hole. No runtime is
authorized and no foundation PASS may be treated as complete Task3.

Concentrate on relational/state invariants and actual producer coupling: SQL NULL
constraint behavior; current-summary replacement and honest retained-source fallback;
exact immutable operation/revision fencing at reservation/route/receipt bind seams,
not only phase transitions; allowed transition/precondition completeness; replay
without resurrection; existing non-success accounting versus successful receipt
verification; source/coverage deletion lifecycle; and restart ordering. These are
questions to assess independently, not pre-rated findings or mandates to approve.
Inspect outside source only for a specific named risk, and identify it in the report.

Binding global constraints copied from governing plan:
- GET has no write, provider, WAN, cleanup, migration, grant or reservation effect.
  Current snapshot validity is at most five seconds and never authorizes a later
  provider send.
- Dependent retained source metadata must use the approved audit-source contract.
  Do not manufacture a retained sidecar to evade that approval, assign legacy rows
  to the current owner, or substitute a commitment whose source cannot be reopened.
- latest_receipt_id is a genuine selected-operation SearchReceipt ID or null,
  never an AuditReceipt ID. Unknown expected cost is a read failure, not zero.
  Search costs exclude tool-free reasoning/STT/TTS charges.
- Exact legacy display order is validated (issued_at UTC, canonical route UUID
  bytes) until new instrumented admissions exist; that tie-break is never called
  historical admission order. Missing legacy citation phase is unavailable.

Write ONLY .superpowers/sdd/search-status-task3-blueprint-review.md via apply_patch.
Report Spec Compliance and Design/Implementation Readiness verdicts, Critical/
Important/Minor findings with exact line citations, and bounded corrections needed.
No Python/imports/tests/SQL/Node, network/browser/installed data, Git writes, source
changes or child agents. The regression implementer owns Python/SQL. Treat the
blueprint as unverified proposals, not approval evidence. Return concise findings
and artifact hash, not a new alternative design document.
