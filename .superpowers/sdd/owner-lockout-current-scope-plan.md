# Bound-lease current scope implementation plan

> **For agentic workers:** REQUIRED SUB-SKILL: superpowers:executing-plans. ROOT alone implements/runs Python; independent agents are source-only.

**Goal:** Derive authenticated actual installation/current-owner scope in the bound original for mandatory family guards.
**Architecture:** Add lease API; share existing closed identity SQL validation without synthetic expected scope; preserve old comparison API.
**Tech Stack:** Existing Python/Pydantic/SQLCipher/pytest/venv, no dependencies.

## Constraints

All constraints in owner-lockout-current-scope-design.md apply. Existing linked worktree verified, no new checkout/Git writes. ROOT-only runtime;180sec process-group bound,512MiB disk floor,max2 concurrent; test/mypy scratch /private/tmp/tuntun-current-scope.bIDvsj.

## Task 1: Actual current scope from a bound lease

Files:
- apps/core/src/tuntun_core/services/auth/owner_lockout_ports.py
- apps/core/src/tuntun_core/adapters/sqlcipher/owner_lockout_repositories.py
- apps/core/src/tuntun_core/deploy/owner_lockout_scope.py
- tests/integration/storage/test_owner_lockout_current_scope.py

Complete implementation blocks are in owner-lockout-current-scope-delta.md, fully ROOT-read before this plan. Port signature:
require_current_scope_in_uow(uow, *, household_id:UUID, owner_subject_id:UUID)->OwnerLockoutScope.
Shared helper verifies same existing database/intent/closure/identity checks; old expected helper delegates unchanged. Lease exact original/nonnilIDs are checked before native context or SQL. No arbitrary expected scope/public provenance.

- [x] Read and apply complete proposed tests from owner-lockout-current-scope-tests-delta.md before production edits. These use actual signed fixture records and same-original fullSQL snapshots, not seeded fake scope.
- [x] Run missing-method positive RED with bounded pytest -q --tb=short -p no:cacheprovider and --basetemp=/private/tmp/tuntun-current-scope.bIDvsj/red. Require exact missing lease method at test body, not fixture failure.
- [x] Read independent proposal review and apply exact code blocks to the3productionfiles.
- [x] Run all8newcases bounded under /private/tmp/tuntun-current-scope.bIDvsj/green; preserve the SQL-tamper arrangement failure and verify the corrected whole module under /corrected. Verify actual current generations, unchanged old API and precise denials/read-only/positive custody.
- [x] Independently review applied source/test oracles. Address concrete blockers, do not arbitrarily expand matrix.
- [x] Run inherited closed-scope15 and affected qualification reader5/auth+security/contracts in separate bounded groups.
- [x] Run strictmypy3productionfiles, Ruff/format4, inspect final source and pin hashes. Preserve any failures and formatting lineage.
- [x] Record exact runtime/review evidence in current-scope-root-verification.md and update handoff/progress/boundary. Keep full goal active, no full-family/homeplay completion claim.

Self-review: no schema/provenance expansion; no expected-scope fabrication; old closed/current validation preserved; read-only in caller original; pre-entry shared mutation custody and mandatory writer guards remain separately required.

Evidence: current-scope-root-verification.md records missing-methodREDf7ab9e, corrected8native,20inherited,335units/security/contracts, finalmypy3/Ruff4/format4 and four-file pins. Original sql_closure arrangement failed the existing immutable transition trigger; only the test's external-fence mismatch arrangement changed. No production weakening or scope reduction.
