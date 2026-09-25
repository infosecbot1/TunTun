# Pure history snapshot tests — authoring-only parallel preparation

This is preparation for the already adopted Task3 pure-history boundary, not a
new endpoint, source authorization or partial-history implementation. Root has
read the exact formal contracts and approved only independent test authoring.

Read docs/superpowers/plans/2026-09-21-owner-approval-read.md lines36–64 (binding
global constraints) and lines683–781 (complete frozen pure-history boundary),
plus owner-approval-action-event-hooks-root-adjudication.md and
owner-approval-memory-event-hooks-root-note.md. These exact record fields,
function names, bounds and authority distinctions are requirements.

Own only NEW tests/unit/api/test_owner_approval_history_snapshot.py and
.superpowers/sdd/owner-approval-history-snapshot-test-note.md. No production,
existing test, package init, formal plan or fixture edits. No Python imports,
collection, test execution or statics until root release; shared graph gates are
live. Existing pure evidence/claims/source models may be read as text to resolve
exact shapes. Do not inspect unrelated code or build a duplicate database harness.

Author tests for only approval_history_snapshot_from_data's closed normalization:
- Root grammar clarification: UUID/time fields in both input and snapshot are
  exact UUID/aware zero-offset datetime primitives (or permitted None), not
  strings. Text/enums/key IDs/MACs remain exact strings. Task5 selector owns strict
  canonical stored-string parsing before transfer, as accepted Overview does;
  these pure tests do not substitute for Task5 SQL parsing evidence. Source-local
  scalar shape belongs here; do not invent cross-row/signature/history chronology
  policy in this normalization-only file.
- Exact immutable snapshot/row construction from primitive data for all nine
  declared tables; preserve UUIDs, canonical UTC times, nullable values and bytes.
- Exact tuple/row/field grammar; reject duplicate/missing/extra fields, unknown
  tables, wrong exact scalar types and bool-as-int; no arbitrary dictionary escape.
- Current source enum and identity/version/time contracts, including exact v1,
  action actor/generation pairing and large valid integer generations, nullable
  original support fields only where actual declared source permits them.
- Duplicate identities/conflicting support entries are rejected, not last-wins.
- Candidate4096 and total-support4096 limits are checked independently, +1 fails;
  a mixed action/memory candidate set counts together. No SQL/await/auth callback
  or private body columns. Keep boundary fixtures compact and synthetic.

Do NOT implement final history verification/projection/dedup, cryptographic mock
success, SQL writer tests, eventual status precedence or current guardian policy
in this normalization-only file. Do not invent a grant/action ID for the retained
direct non-child path. Unknown source facts must be reported, not guessed. The
later verifier and actual producer integration retain their full plan obligations.

No RED claim while future module is absent or unexecuted. Report authored cases,
any precise interface ambiguity, source references used, exact new file hash and
that no test/import/source execution occurred. Full implementation/behavioral RED
waits root release and must not count a missing import as behavioral RED.

Workdir /Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition
apply_patch only; no Git/install/network/listeners/browser/realDB/credentials/
native/provider/VPN/Reachy/process scans. Do not expand this bounded task.
