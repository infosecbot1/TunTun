# Task 1 review — child memory proposal authority

## Spec Compliance

- ❌ Issues found: retry comparison adds an exact child-class requirement that the design explicitly excludes (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1027`; design `docs/superpowers/specs/2026-09-20-child-memory-proposal-authority-design.md:54`). The integration verification also omits several expressly required cases; see Important issues below.
- ✅ The bounded implementation uses the requested purpose and full draft/context/snapshot canonical payload, without a sentinel commitment (`apps/core/src/tuntun_core/services/memory/child_authority.py:53`). Production supplies the real consent service and existing action-parameter commitment instance (`apps/core/src/tuntun_core/bootstrap/action_memory.py:660`; existing instance construction confirmed at line 572).
- ✅ Revision 0019 follows 0018, adds only the authority table plus its supporting proposal index, enforces the principal field/FK constraints, and refuses populated downgrade (`apps/core/migrations/versions/0019_child_memory_proposal_auth.py:6`, `:17`, `:89`). Package mapping and current-head assertions advance while the historical 0018 link remains (`apps/core/pyproject.toml`; `tests/integration/storage/test_migrations.py:267`).
- ⚠️ Cannot verify from this task diff: preservation of all 206 baseline paths, unchanged Git/index state, or the full prior expiry/async/guest behavior. These require the controller's preservation audit and previously reported regression evidence. Negative-test-before-guard chronology is also not established by the report; it records only the positive capture RED and packaging RED.
- ⚠️ Follow-on action-backed child approval, record authority, recall/export enforcement, reapproval, browser support, and installed/home readiness remain outside this increment, as explicitly recorded at design lines 21–24 and 148–157. This review does not approve those capabilities.

## Strengths

- Proposal and authority inserts occur together inside the caller's `run_sync` operation, and the retry branch never updates the stored snapshot (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:199`, `:259`). The explicit rollback test observes both rows within the UoW and neither afterward (`tests/integration/memory/test_child_memory_proposal_authority.py:705`).
- Legacy direct child create/replace/delete and decide are closed before mutation, including classification of the actual stored replacement target (`apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:150`, `:163`, `:339`, `:412`; `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:274`). Child read/export compatibility fixtures are explicitly marked as legacy SQL setup rather than successful approval (`tests/integration/memory/test_sql_memory.py:493`; `tests/integration/data_lifecycle/test_export_delete.py:1130`).
- The independent real-HMAC tests bind draft, context, historical snapshot, key, purpose, and digest; comparison checks algorithm/key ID and uses constant-time equality (`apps/core/src/tuntun_core/services/memory/child_authority.py:74`; `tests/unit/memory/test_child_authority.py:152`).

## Issues

### Critical (Must Fix)

- None found within the bounded source review.

### Important (Should Fix)

1. **Do not require the current child class to equal the historical captured class.** `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1027` excludes only capture time and commitment before comparing the entire stored/current authority models. Consequently, K2→N1 or N1→K2 with unchanged subject authority generation, guardian, and receipt denies an otherwise valid retry. Design lines 54–56 explicitly require current K2/N1 membership and the same authority generation, while preserving the captured class as authenticated historical data. Continue authenticating the original class through the HMAC, but exclude it from current-authority equality (and retain the current membership guard). Add a real-consent retry regression proving an allowed class transition preserves every original proposal/authority field and still rejects tampering with the captured class.

2. **Complete the required integration evidence for the authority and replacement boundaries.** `tests/integration/memory/test_child_memory_proposal_authority.py:543` changes guardian generation and subject generation together; the real consent service rejects the stale guardian relation before the new snapshot comparison (`apps/core/src/tuntun_core/services/identity/consent.py:439`). This does not exercise subject-generation comparison or valid replacement-consent rejection. The remaining retry cases at line 666 cover only missing evidence, tampered commitment, and changed draft. There is no successful unchanged retry preserving capture time/commitment, no replacement through the real consent service followed by rejected retry, no isolated child-generation drift with otherwise valid consent, no guardian-ID replacement with valid current consent, and no child replacement staging matrix exercising matching/missing/deleted/wrong-child/wrong-household/stale-version targets. These are explicit Step 2/3 and design verification requirements, not merely additional coverage suggestions. Add focused real-composition tests that reach the intended guard and assert exact unchanged proposal plus authority rows. Also fulfill the specified worker-boundary check: the helper at line 347 currently returns mutable dictionaries, and no test reads the production envelope and asserts immutable detached values. The positive test at line 359 counts records but does not assert zero approval grants; add that requested assertion. The rollback case at line 705 should additionally cover an exception after both inserts, as the brief specifies. The migration preservation test at `tests/integration/storage/test_child_memory_proposal_authority_migration.py:72` seeds only one legacy child record and checks only its subject ID; extend it to the requested adult/legacy-child data with full before/after equality and no backfill. These omissions leave acceptance claims broader than the exercised behaviors.

### Minor (Nice to Have)

- Reported pytest output still contains the inherited `LangChainPendingDeprecationWarning` (`.superpowers/sdd/child-memory-proposal-authority-root-verification.md:7`, `:27`, `:37`), and strict typing reports an existing unused override note at line 52. This is baseline noise, not a new defect in this increment; track separately rather than describing the output as pristine.

## Checks and limits

- Read the complete supplied 23-file baseline-relative v2 diff. The first large tool response truncated its middle; recovered that missing portion in bounded reads. No changed production file was reread wholesale. Narrow searches supplied exact source line locations.
- Named outside-diff risk check: whether guardian-generation retry tests actually reach the new snapshot comparison. Inspected only `ConsentService.require_current_in_uow` (`apps/core/src/tuntun_core/services/identity/consent.py:372`); it rejects the mismatching guardian generation first, confirming the coverage gap.
- Named outside-diff risk check: whether the provider fixture's temporary `PRAGMA foreign_keys=OFF` leaks into staging through connection reuse. Inspected `apps/core/src/tuntun_core/adapters/sqlcipher/engine.py:14`; `NullPool` and fixture connection close prevent that leak. No issue found.
- Used the supplied root evidence of 205 distinct selected passing cases, 19-file Ruff/format success, and strict typing success for four source files (`.superpowers/sdd/child-memory-proposal-authority-root-verification.md:39`, `:44`). Did not add overlapping implementer/unit/packaging runs to that total or rerun covered tests. The findings above follow directly from source and absent required cases.
- No Git operation, dependency change, live-system action, or source edit was performed. The only authored file is this review report.

## Assessment

**Task quality: Needs fixes.** The persistence structure and keyed envelope are coherent, and the packaging change is scoped correctly. The unintended child-class requirement and missing explicitly required integration evidence prevent approval of Task 1 as complete.
