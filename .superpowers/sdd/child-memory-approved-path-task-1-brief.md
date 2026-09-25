# Task1 implementation brief — real core child memory approval

Read child-memory-approved-path-spec.md through Task1 and its completion constraints;
that is your complete requirement. Read child-memory-passkey-assurance-seam.md for
the precise per-proposal floor integration (owner factor issuance is Task3, not yours).
Do not read/reimplement the stale first-capture designs:0019 and exact revocation
are already accepted. Current217dirty baseline is preserved under this prefix.

You own Task1 source/test/generated/packaging files enumerated in the plan's Task1
file paragraph. TDD and actual SQL integration required; no commits/Git writes/
install/live systems. Use apply_patch, local generators/formatters allowed. Existing
linked worktree only. Full feature will require Task2projection and Task3prepared
WebAuthn; don't fake those in Task1 tests or claim completion beyond your task.

Core new writer belongs in child_memory_decisions.py, not a large addition to
local_memory.py. Reuse existing proposal SQL parsing helpers carefully (a small
focused helper extraction with all callers preserved is allowed if required to
avoid circular import; no unrelated restructuring). Current capture authority
types are internal BaseModel and cannot escape run_sync; do not widen the adapter.
Actual query/persistence types plus signatures are in the spec. All six durable
content kinds/create/replace must be supportable; provider preference output is
unchanged. Bare signed DTO/ApprovedMemory is not a grant. Preserve public guards.

Use actual current-owner authority for owner-only kinds; exact child consent plus
guardian remains required too. Record history must not FK to mutable current
version or impose no-delete/permanent retention. Keep0019proposal HMAC purpose and
schema unchanged. Newrecord0020no backfill. Update actual current-head packaging/
fixtures only, not historical feature revision constants.

First add failing tests for actual missing core writer behavior; missing-import
failure alone is insufficient final RED evidence. Test real provenance/staging and
ActionMutationCoordinator grant consumption, not a fake provider/auth bool. For this
core boundary only, a credential-boundary seeded grant may isolate the layer and
must be labeled; Task3 will prove real WebAuthn. Ensure rollback fault happens after
observed real consumed-grant SQL, and actual registry invokes new memory provider.

Root baseline before you start:101 memory authority/adult SQL tests passed with
inherited LangChain warning in19.09s. No active root tests or source writers.
Ask if an actual missing requirement blocks you; ordinary helper/constructor
choices are delegated. You may send interface decisions to root as soon as stable
so it can prepare Task2/3 without source overlap. Do not add more plans/audits.

Report .superpowers/sdd/child-memory-approved-path-task-1-report.md: exact RED/GREEN
commands/results, files, generated outputs, self-review, unresolved concerns and
explicit source/test freeze. Run focused tests per change then one covering batch,
Ruff/format and scoped strict production typing. No broad repeated suites. Root
handles independent task review and final verification. Final response <=15lines:
DONE/DONE_WITH_CONCERNS/BLOCKED/NEEDS_CONTEXT, no commits, test summary, concerns,
absolute report path. Do not implement Task2/3 without a separate brief.
