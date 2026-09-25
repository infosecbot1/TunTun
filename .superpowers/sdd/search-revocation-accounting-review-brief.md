# Independent accounting repair review — spec and quality

2026-09-23. Task-scoped source review while the implementation owner finishes
explicit affected-caller runtime gates. This is not full Phase 1/merge review.

Read requirements first: search-revocation-accounting-implementation-brief.md
(e0a24759977eb5c3b6fd49583fd8a76609540c3d8b3ab843534f461a48f8362e).
Read implementer claims: search-revocation-accounting-implementation-report.md
(9804ebfe10c794c4c91c3c4efdd2abe209b70475b9df06e27917cf6a7434c784).
Review frozen diff: search-revocation-accounting-review.diff
(c03051ccf36a2796c6f56747f1b2e350e5a0e35481c75a12acf74e24b7ceb6ea).
All paths are relative to this .superpowers/sdd directory.

HEAD remains f779ee813929fdcf142d4adc681d2704c83f3a09; this is a dirty-worktree
task, NOT a commit-range diff. The 5103-line artifact contains exact dirty-before
diffs for captured primary and A/B caller paths. Its final identity_support
section is explicitly older-reference-only because the exact pre-accounting
dirty copy was missed. Review current helper/fixture sections as source and
retain that provenance limitation; do not represent the reference as exact.

Global requirements copied from the task contract:

- "Normal guard settlement and the existing reconciler use it too. Retain real
  pricing/usage verification, transport rules, charge/totals/cap calculation,
  exact reservation CAS, unique ledger insert, and freeze facts. No nested UoW,
  second pricing engine or weaker SQL settlement is permitted."
- "Terminal replay is read-only, exact and idempotent. For attributable retained
  terminal sources require real matching call/reservation/unique ledger and
  authentic committed pricing/usage/conservative proof, rather than just settled
  columns. Missing, contradictory or duplicated accounting is an error, not
  zero or authorization to backfill historical state."
- "Roll back the original revocation UoW before recording any required guard
  freeze in a separate owned transaction; bound facades cannot open a nested
  UoW or borrow another task's transaction."
- "Compose ONE actual BudgetGuard for the production SQLCipher factory/clock/
  evidence/catalog/configured limits. Build it before the identity workers and
  pass the same instance to CoreContainer and every subject/search revocation
  consumer/facade."
- "Do not introduce a mutable late-binding service locator, second guard, or
  allow-all/default SQL settlement path to dodge constructor wiring."

Read the full diff once (paginate as needed); only read additional current file
context where a changed function is cut off or a concrete cross-file risk needs
one focused check. Name each such risk and check in your report. Constructor
contracts/transaction ownership are legitimate cross-file risks. Do not crawl
unrelated code or rederive the whole branch diff. Treat the report as claims,
including rationale and test counts, and compare them with actual source.

Check both spec compliance and code quality: authentic settlement, exact
terminal/released replay, first-release evidence/binding, rollback/freeze
ownership, composition and registration timing, supported services-only scripts,
real denial/rollback/idempotency tests, and changed callers. Separate unchanged
future profile cleanup/Search Status work from this bounded accounting task.
Report any task requirement that cannot be verified from this frozen snapshot
as an explicit unresolved item, rather than silently claiming it complete.

SOURCE ONLY. No Python/import/pytest/static/SQL/Node/runtime, Git mutations,
network/browser/listener, installed DB, credentials, robot/VPN, or child agents.
Do not rerun author tests; recommend exact focused checks for a concrete doubt.
All runtime belongs to the implementer. Production/focused paths are frozen;
if a coordinated correction changes them, root will supply a separate delta.
Do not edit source/tests. Only write the review report below via apply_patch.

Write search-revocation-accounting-independent-review.md. Start with explicit
spec verdict and task-quality Approved/Needs fixes, then strengths, Critical /
Important / Minor findings with exact file:line, what is wrong, impact and a
bounded correction; include unresolved cross-task/evidence checks. Assess known
warnings/provenance honestly. No preamble or generic readiness claim. Root will
adjudicate findings and run independent verification before acceptance. Return
a compact verdict/counts/hash and unresolved items to root.
