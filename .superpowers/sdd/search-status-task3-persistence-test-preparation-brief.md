# Task 3 persistence tests — parallel source-only preparation

2026-09-23. Prepare actual test source for the accepted durable foundation while
the ordinary-cleanup author owns Python/SQL. This is test preparation, not a
production/migration/runtime release or Task 3 acceptance.

## Exact ownership

Create only `tests/integration/search/test_search_status_persistence.py` and
`.superpowers/sdd/search-status-task3-persistence-test-preparation-report.md`.
Verify the test path is absent before creation; stop on an existing owner.
All edits use apply_patch. Preserve the existing dirty worktree. No new agent,
Git write, worktree, install/sync, Python/application import, pytest, SQL, Ruff,
mypy, Node, network, provider, browser, installed database or device operation.
Root will grant the runtime lane later to a single implementation owner.

## Governing contract

Read `search-status-task3-design-acceptance.md`, then the accepted blueprint
`search-status-task3-repository-blueprint.md` sections 1–8 for schema/evidence,
source proof, coverage, selection and genuine-fixture requirements. The final
accepted blueprint hash is
`b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`.
Section 10 governs later new-operation writers; do not invent fake admission or
cleanup authority in these legacy tests. This preparation covers only initial
legacy install/read evidence, not the complete Task 3 test matrix.

## Required first test slice

Build production-shaped legacy fixtures through actual BudgetGuard reservation,
canonical route persistence/consumption, real call transport/finalization,
authenticated provider usage and settlement, and actual SearchReceipt store.
Use existing synthetic budget fixtures and private scratch SQLCipher, never live
data or direct happy-path ledger/index/source fabrication. The fixture accepts
explicit household/subject/turn/route UUID, issue time, receipt presence/outcome,
and settlement ordering so tests can prove ownership and ordering rather than
accidentally using random unrelated identities. Reuse existing fixture patterns
without modifying their source or importing a test helper that cannot express
the required identities.

Author cases for: incomplete coverage versus complete empty; equal issue-time
UUID-byte ordering; reversed settlement order; latest settled route without a
receipt despite older answered receipt; answered/rejected source receipt truth;
two-household isolation; malformed canonical route/key, orphan receipt and
missing accounting rejection; missing/incomplete coverage marker; installation
rollback after partial work; and more than 256 genuine legacy routes crossing
the keyset boundary. Cases should call the concrete repository install/select
interfaces and assert exact immutable evidence fields, not incidental SQL text.

For pre-upgrade fixtures target the actual accepted predecessor head
0022_owner_approval_evidence (re-read the graph source); create genuine sources
before migration to the not-yet-created `search_status_lifecycle_v1`. The future
single migration writer must still validate the then-current graph. Do not add
or run migration source now. Clearly document missing implementation dependencies
and how the future runtime owner will distinguish them from fixture mistakes.
Do not use skip/xfail, mark not-implemented as passing, patch verification to
return evidence, or introduce a production legacy-writer bypass.

Root selects the concrete future repository constructor
`SqlSearchStatusRepository(*, budget_evidence: BudgetEvidenceService, clock: ClockPort)`.
It uses the accepted shared synchronous source-verifier functions with that
evidence dependency and the caller's UoW; it owns neither a UoW factory nor a
transaction. This is a minor internal spelling choice, not another verifier API.
If another exact unpublished symbol blocks coherent tests, report the precise
question. No declaration of behavioral RED or passing evidence is possible
without runtime.

Root additionally fixes two error spellings: a `SearchStatusSourceUnavailable`
has exactly one closed reason string as its sole exception arg. An injected
SQLite trigger abort during installation propagates the existing SQLAlchemy
DatabaseError hierarchy, with complete caller-UoW rollback; do not label it a
semantic source fault or catch arbitrary exceptions in the test.

## Report

Return source-prepared status, exact SHA-256, dependencies/questions and test
inventory. Freeze the file after handoff. This is parallel test authorship;
remaining new-operation/CAS/ownership/producer/recovery and full acceptance
requirements stay intact in the governing plan.
