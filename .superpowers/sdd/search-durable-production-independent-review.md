# Durable production binding — independent source review

Date: 2026-09-24

Reviewer: `/root/durable_binding_review`

## Verdicts

- **Spec: PASS for the dispatched eight-file implementation checkpoint.**
- **Quality: PASS for the reviewed source checkpoint; no actionable findings.**
- **Full durable-slice acceptance / release: not established.** Positive caller
  fixture conversion, the broader reader/removal regression matrix, unresolved
  lifecycle cleanup, installed-state qualification, and release gates remain
  outside this checkpoint. This is not approval to activate a partial slice.

## Scope and method

Read the implementation brief, embedded requirements, implementer report and
follow-up, both complete new test modules, the new migration and codec, and the
existing-file deltas against the four retained beforeimages. Inspected surrounding
start/read/index/install/removal control flow and relevant fixture, session-manager,
factory-shutdown, subject-snapshot and evidence-service code. Used actual current
sources, not the stale review patch.

The authorized follow-up schema-oracle adjustment and redundant-cast removals
were reviewed. The schema adjustment keeps historical source-row, schema, backup,
and 0023 assertions; it explicitly enumerates the six additive sidecar objects and
asserts that the sidecar remains empty.

This reviewer ran only source-reading, read-only beforeimage comparisons and
hashing. No imports, application runtime, tests, lint/formatting, migrations,
dependency operations, Git writes, network, installed-state or robot actions.
ROOT owns all runtime evidence and its final qualification decision.

## Strengths and checked invariants

- Migration 0025 is additive after the existing 0024 head: no old-row rewrite,
  adoption, coverage-complete transition, cascade, or historical migration edit.
  The immutable row and owned-delete triggers preserve retained evidence;
  downgrade refuses any nonempty sidecar before dropping its own objects.
- The codec freezes the configured budget-evidence root and key ID, uses a new
  commitment purpose, authenticates every persisted field other than the MAC,
  preserves signed-64 integer values as decimal strings, and validates exact
  storage types, canonical UUID/time forms, and guest/verified null groups.
- Start retains the original process check and subject-current checks. Sidecar
  insertion is before current-row insertion in the same original transaction as
  the household sequence and candidate. Collision checks include the sidecar;
  there is no optional subject bypass or compensating second transaction.
- All seven specified reader/binder integration points are present. Current and
  retained admitted projections authenticate their binding; canonical route
  subject/generation is compared at bind and proof. Legacy keyless route indexes
  stay explicitly unbound. Historical reads do not renew identity expiry or
  require the current subject to remain active.
- Route-removal inventories authenticate admitted linkage before capture. The
  existing owned removal leaves the current operation and sidecar intact; no
  standalone erase or terminal-current writer was introduced.
- Packaging includes the new migration. Makefile changes are confined to physical
  line 100, with the new asset/head/empty-table/member assertions in the required
  positions and existing quoting, dollar escaping, continuation and status-table
  assertion preserved. No wheel execution is implied by the source check.
- New production tests use genuine production capture and start, including guest
  and actual persisted adult cases. Atomic-failure tests cover sidecar, current
  and watermark writes and compare all table rows after rollback. Tamper and
  unknown-root negatives use specific refusal oracles rather than rejected
  custom objects crossing the native-worker result boundary.
- The new migration fixture acquires its lease before native DB work, retains
  each original before awaiting entry, runs Alembic on the supplied original
  SQLAlchemy connection, retains actual shutdown tasks, records uncertainty
  persistently, and gates dispose/exact scratch unlink/lease release on terminal
  evidence. Schema-only fake MACs are clearly not claimed as authentication.

## Findings

No Critical, Important, or Minor findings in the dispatched source checkpoint.
Known pending integration is not relabeled as a newly introduced source defect,
and absence of findings does not claim complete lifecycle or failure-path coverage.

## Runtime evidence boundary

Read ROOT's final report and inspected the matching terminal-result records in
`search-durable-production-root-terminal.json` (SHA-256
`5ba98bd4111cc01d6500a27254a5842fb7c2bbfeebca915bf934162e83bb5e84`).
The genuine prechange missing-linkage RED, first 30-test pass, intermediate
350-pass/one-failure schema-oracle run, and two strict redundant-cast findings
remain recorded. The reviewed follow-up addresses those source issues.

Final supplied evidence is 351 passed / one inherited warning in 27.86 seconds
(`81dfd9`), strict checks passed for two production files (`347a04`), Ruff checks
passed for six files (`d59c7a`), and format checks passed for six files (`bdfe20`).
ROOT made one formatting-only comprehension wrap in the schema test after the
351-case run; that exact current comprehension was inspected. There was no second
post-wrap test run, and this review does not invent one. The final review-v2 patch
hash was independently read as
`c7f0e673633357c08914cda4add279a7885b9d22765f637634b29e23aaa23db7`.

These are ROOT's recorded results, not runtime reproduced by this source-only
reviewer, and do not establish full-slice or release acceptance.

## Reviewed current source hashes

SHA-256, read directly after the follow-up and ROOT formatting:

```text
ca7a7b66e9696022b99d2d6c274576ee1f9d8bf738c815a5a103b255ceb6a798  apps/core/migrations/versions/0025_search_operation_subject_binding.py
c7014a60fa27ab58140985b9f58b7a85971c647176da07e61d7a04205606da05  apps/core/src/tuntun_core/adapters/sqlcipher/search_subject_bindings.py
bea4b00823d68edf04bdd1160d5a0d59842b8de4b693da0153b1dfa22f7cc2b2  apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
b8643b0e32fc152a7ef48a9336faacb2addfa7365a97c389339bbe92564b3af3  apps/core/pyproject.toml
474110a54996574ed856e5ac1f4f139bc13ec14789e8c39b70b2d7d3907244c6  Makefile
348637fc4535fc91b3f0afca27b4d7719bd9fa2658190ebb5078fb8b1d0c7243  tests/integration/search/test_search_status_schema.py
2250e7be25ff197014c53eb09fafebfb9178757b51b91eb4c75e8c6da9998312  tests/integration/search/test_search_durable_subject_binding.py
2a63aa6e35ad7d2a3579bef85368ebf35026a300cb479de1f3344db570ff7236  tests/integration/search/test_search_subject_binding_migration.py
```
