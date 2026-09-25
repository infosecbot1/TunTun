### Spec Compliance

- ✅ Spec compliant. Proposal-approved creates derive episodic expiry from the captured decision timestamp and the finally approved content kind (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1043`), while proposal-approved replacements opt into preserving the stored nullable deadline (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1068`). The private repository helper preserves only when explicitly requested and leaves ordinary repository replacement on the existing explicit finite/null path (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:242`, `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:265`).
- ✅ The permanent SQLCipher regressions cover both approval routes, all three deadline states, content-kind changes, decision-time anchoring, exact-deadline exclusion through the public query service, direct repository finite/null replacement, rollback/fail-closed cases, and reject/expiry no-ops (`tests/integration/memory/test_sql_memory.py:867`, `tests/integration/memory/test_sql_memory.py:938`, `tests/integration/memory/test_sql_memory.py:1019`, `tests/integration/memory/test_sql_memory.py:1119`, `tests/integration/memory/test_sql_memory.py:1673`).
- ✅ No schema, public contract, reader, UI, worker, backfill, pinning, review-date, or working-session lifecycle change appears in the bounded diff; the only production edits are the private writer path and its lifecycle import (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:34`, `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:242`).

### Strengths

- The preservation flag is private, keyword-only, and defaults off, which cleanly separates proposal replacement semantics from the direct repository's explicit-value semantics (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:242`).
- The existing deadline is selected, parsed, persisted, and returned within the same helper/transaction, avoiding a second lookup or clock read (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:252`, `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:265`, `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:282`).
- The create path uses the already captured `now_text` for both creation and retention calculation, so the 180-day anchor cannot drift between clock reads (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1043`).
- The failure regressions inspect durable memory and proposal state after stale, deleted, cross-subject, and forced proposal-status-CAS failures rather than merely checking exceptions (`tests/integration/memory/test_sql_memory.py:1019`).

### Issues

#### Critical (Must Fix)

- None.

#### Important (Should Fix)

- None.

#### Minor (Nice to Have)

- `.superpowers/sdd/memory-retention-task-1-report.md:89`: the reported verification run is not pristine because it emits one existing third-party `LangChainPendingDeprecationWarning` (`.superpowers/sdd/memory-retention-task-1-report.md:92`). This does not undermine the bounded repair, but the repository should separately upgrade the emitting dependency or add a narrowly justified warning filter so future task runs have a clean signal.

### Assessment

**Task quality:** Approved

**Reasoning:** The minimal production change implements the requested expiry selection and preservation semantics without broadening contracts or scope, and the real-database tests exercise the important persistence, boundary, compatibility, and rollback cases. The only issue is pre-existing third-party warning noise in otherwise successful verification.
