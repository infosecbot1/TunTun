# Memory-retention compatibility audit — 2026-09-20

## Result

The bounded writer repair is compatible with the current public contracts if it
keeps both policy choices inside `LocalMemoryProposalService`: calculate the
180-day deadline only for proposal-approved **creates** whose final content is
episodic, and ask the private SQL helper to preserve the existing deadline only
for proposal-approved **replacements**. Do not default in
`_insert_memory_record`, and do not change the three-argument public
`MemoryRepositoryPort.replace` contract.

## Concrete production reachability and contracts

- Production composition constructs `SqlMemoryRepository` and the concrete
  `LocalMemoryProposalService` with the real action-parameter verifier at
  `apps/core/src/tuntun_core/bootstrap/action_memory.py:663-669`, exposes that
  service on `ActionMemoryRuntime` at `:693-704`, and passes it to
  `AssistantProposalStager` at `:675-691`.
- The concrete upstream staging caller uses `stage_in_uow` inside its caller's
  existing transaction at
  `apps/core/src/tuntun_core/services/providers/proposal_staging.py:244-300`.
  A repository search found no other production caller of
  `_replace_memory_record`: its two callers are the proposal writer at
  `apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:1058-1064` and
  direct `SqlMemoryRepository.replace` at
  `apps/core/src/tuntun_core/adapters/sqlcipher/memory_repository.py:389-397`.
- The public repository protocol remains exactly `(memory_id,
  expected_version, memory)` at
  `packages/contracts/src/tuntun_contracts/ports.py:172-184`; the explicit
  nullable lifecycle value is part of `ApprovedMemory` at
  `packages/contracts/src/tuntun_contracts/memory.py:195-207`. A private
  keyword on `_replace_memory_record`, defaulting to current explicit-value
  behavior, therefore avoids fake/provider/port breakage.
- `decide` applies the memory mutation and proposal-status transition in one
  synchronous SQL transaction and commits once
  (`apps/core/src/tuntun_core/adapters/sqlcipher/local_memory.py:194-238`). The
  preservation read must stay inside `_replace_memory_record`'s existing
  select/compare/update operation (`memory_repository.py:242-296`), not become
  an async repository read before that transaction.
- The accepted default is already centralized as approval-time plus 180 days
  in `apps/core/src/tuntun_core/services/data_lifecycle/retention.py:162-188`.
  Both production readers use strict `valid_until > now`, so equality is
  expired (`local_memory.py:302-319` and
  `memory_repository.py:443-457`).

## Adjacent permanent regression coverage required

Use `tests/integration/memory/test_sql_memory.py`; it already exercises public
stage/decide, the real parameter verifier, durable rows, and production query
policy. Add/retain focused cases for:

1. Proposal replacement through ordinary approval and commitment-bound edit
   approval preserving future, past, and null deadlines; include kind changes
   to and from episodic. Assert the durable row and returned record retain the
   exact deadline, and assert the public query excludes past/equal deadlines.
   The closest existing test is
   `tests/integration/memory/test_sql_memory.py:908-1009`.
2. New episodic create using the single captured approval/creation time, not
   `occurred_at`, staging time, or a second clock read. Cover delayed approval,
   edit-to-episodic (gets 180 days), and edit-from-episodic (does not). The
   existing approval/auth seams are at `:1353-1419` and `:1645-1708`.
3. Direct repository compatibility: explicit finite-to-null,
   null-to-finite, and finite-to-different-finite replacements still write the
   supplied value; direct episodic create with explicit `None` remains `None`.
   This belongs beside `:1183-1213` and `:1249-1282` and prevents accidentally
   moving proposal policy into `_insert_memory_record`.
4. Transaction failure: stale version, deleted target, household/subject
   mismatch, or failed proposal-status CAS leaves both the memory row and
   proposal state unchanged/pending. Existing nearby coverage is
   `:955-1003` and `:2035-2053`; the new assertions should inspect both tables,
   not only an empty query.

Keep the existing policy/shape guards in the scoped batch:
`tests/unit/data_lifecycle/test_retention.py:45-55` proves the canonical
180-day calculation; `tests/property/test_memory_proposal_fuzz.py:32-174`
guards the closed provider-to-draft boundary; and
`tests/e2e/test_memory_approval.py:8-33` guards the synthetic approval gate.
The ignored reproduction is useful diagnosis, but is not a substitute for the
permanent integration cases.

## Fixture safety and scoped command

The memory integration fixture is private and synthetic: fixed test-only keys
and IDs (`tests/integration/memory/test_sql_memory.py:62-93`), a
`tmp_path/private` mode-0700 directory (`:368-372`), and an explicitly keyed
temporary SQLCipher database migrated and disposed per test (`:375-427`). It
does not read environment credentials, installed data, Keychain, sockets, a
provider, or a subprocess. The retention, proposal-fuzz, and approval-gate
files are in-process synthetic tests. The diagnostic additionally hard-denies
socket/DNS/subprocess calls at
`.superpowers/sdd/test_memory_expiry_reproduction.py:23-31`.

Recommended bounded verification from this worktree after permanent tests are
present:

```sh
.venv/bin/python -m pytest -q \
  tests/integration/memory/test_sql_memory.py \
  tests/unit/data_lifecycle/test_retention.py \
  tests/property/test_memory_proposal_fuzz.py \
  tests/e2e/test_memory_approval.py \
  --tb=short
```

Do not include the apparent composed-runtime selector
`tests/integration/identity/test_production_container_wiring.py::test_production_container_exposes_action_memory_runtime_and_facades`
in this constrained command: `ProductionContainer.build` instantiates
`MacOSKeychainSecretProvider` at
`apps/core/src/tuntun_core/bootstrap/container.py:2228`, which is outside this
audit's explicit no-Keychain boundary. Source inspection above establishes the
composition edge; root can handle broader composition verification separately.

## Risks and scope classification

### New-change compatibility/transaction risks to gate

- **Preserved value must be exact and returned consistently.** Selecting only
  scope/version (the current query at `memory_repository.py:250-255`) is
  insufficient. The helper must select/parse `valid_until`, use that same
  nullable value in the update and returned `MemoryRecord`, and must not use
  `COALESCE` (which cannot preserve an existing SQL `NULL` exactly).
- **One approval timestamp.** `decide` captures `now` once at
  `local_memory.py:223-224`. A second clock read for lifecycle calculation can
  make `created_at` and `valid_until - 180 days` disagree. Pass the captured
  instant or parse the exact stored `now_text`; test with a moving/delayed
  clock.
- **Policy must not leak into repository primitives.** Defaulting in
  `_insert_memory_record` would silently change direct repository create
  semantics, while changing `_replace_memory_record`'s default would silently
  break direct explicit null/finite replacement. Proposal-only opt-in is the
  compatibility boundary.
- **No partial approval.** Any preservation decode, stale/deleted/scope check,
  update CAS, or proposal-status CAS failure must raise inside the same UOW so
  neither table commits. This is especially important if the added selected
  deadline is corrupt.

### Pre-existing gaps, not introduced by this repair

- A production decision HTTP/owner-action caller for
  `LocalMemoryProposalService.decide` was not found; production composition and
  assistant staging are real, but installed decision reachability is not proven
  by this repair. This limits readiness claims, not the correctness of the
  bounded writer fix.
- Direct repository creation can intentionally store nullable lifecycle data,
  and historical `NULL` rows have no provenance distinguishing a pin from a
  missing default. Backfill/pinning inference remains unsafe and out of scope.
- Working-session expiry, annual-review persistence, purge/maintenance workers,
  retention-change authorization, and installed/home-play readiness remain
  pre-existing unimplemented or separately verified surfaces. The repair must
  not claim them.
