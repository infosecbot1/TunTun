# Search Status Task 3 persistence tests — source preparation report

2026-09-23. Status: **source prepared only** for the initial legacy
install/read slice. This is not behavioral RED/PASS evidence, Task 3 acceptance,
runtime release, migration release, or a readiness claim. The test source was
not imported or executed under this lane.

## Exact source identity

- Prepared test:
  `tests/integration/search/test_search_status_persistence.py`
- Test SHA-256:
  `00f544fd51a65ae056a9667879fd6aca995ea57ec5ca3d806ab1bec333142993`
- Governing accepted blueprint SHA-256, independently rechecked:
  `b5f415f9fedf9ba5ef679c3960484ee139447a752b7049b3f287a01d85bece10`
- Re-read predecessor source:
  `apps/core/migrations/versions/0022_owner_approval_evidence.py`
- Predecessor SHA-256, independently rechecked:
  `9eed68e335539cb88039dcae9b945bd904829fc5b14a4841226df30b7bc6c72d`
- Re-read graph edge:
  `0022_owner_approval_evidence -> 0021_child_memory_locators`.

## Fixture and boundary proof prepared

Each ordinary fixture starts a private scratch SQLCipher database at the exact
predecessor head. The local fixture accepts explicit household, subject, turn,
route UUID, issue time, receipt outcome/presence, terminal call outcome, settle
flag, and settlement order. It uses the real sequence:

1. `BudgetGuard.reserve` and its canonical turn binding.
2. `SqlSearchRouteAuthorizations.persist_issued_in_uow` and
   `consume_for_adapter_in_uow`.
3. `BudgetGuard.mark_sent`, real provider-call transport start, authenticated
   `BudgetEvidenceService.attest_provider_usage`, and
   `ProviderCallRepository.finish`.
4. `BudgetGuard.settle`, with settlement deliberately separable from issue and
   finish order.
5. Optional `ControlledSearchReceiptStore.record` for either accepted outcome.
6. Migration from the predecessor to the future head, followed only by the
   concrete repository `install_legacy_index_in_uow` and `select_in_uow`
   interfaces inside the caller-owned UoW.

No happy-path accounting, route, receipt, legacy index, coverage, or evidence
row is fabricated. Direct scratch mutation occurs only after a genuine chain,
for the named corruption/interruption cases. No skip/xfail, source fake,
verification patch, direct production legacy-writer bypass, or invented
admission/cleanup authority is present.

Every direct corruption callback now consumes its SQLAlchemy driver result
inside the synchronous worker callback and returns `None` across `run_sync`.
No cursor/resource result crosses the async UoW boundary.

## Prepared inventory

The module defines 11 test functions and 13 collected cases after
parameterization:

- Incomplete coverage versus committed complete-empty selection.
- Equal issue-time ordering by route UUID bytes.
- Reversed settlement order plus a later receipt without display reordering.
- Latest settled route without a receipt, proving no older answer is spliced.
- Real answered and no-accepted-public-sources receipt truth, with exact frozen
  evidence fields and source-defined timestamps.
- Two-household selection isolation with overlapping issue times.
- Malformed route payload and noncanonical route key rejection.
- Orphan real receipt rejection with whole-install rollback.
- Missing genuine cost-ledger accounting rejection.
- Distinct missing and incomplete coverage-marker failures, including rejection
  of installation against a deleted marker rather than silent recreation.
- A 257-route genuine legacy corpus: injected SQLite abort on the first insert
  after 256 requires complete transaction rollback. The owned retry installs an
  engine-level statement listener and requires actual route and receipt scans
  to use `key>?`, `ORDER BY key COLLATE BINARY`, `LIMIT 256`, and no `OFFSET`.
  It requires an empty initial cursor and the exact route key at position 256 as
  a subsequent cursor, then checks complete count 257 and selects the source
  beyond that boundary.

The exact legacy evidence assertions cover ordering kind/key, null new-operation
fields, revision, route/turn/reservation/call/ledger/receipt identities,
receipt outcome, issue/reservation/finish/settlement/receipt times, and enforced
null audit/admission/transition fields.

## Required implementation dependencies and runtime discrimination

The later single runtime owner must supply the accepted production artifacts;
they were intentionally absent during preparation:

- `apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py`
  exporting `LegacySearchRouteKey`, `SearchStatusEvidence`,
  `SearchStatusSourceUnavailable`, and `SqlSearchStatusRepository`.
- Constructor exactly
  `SqlSearchStatusRepository(*, budget_evidence: BudgetEvidenceService,
  clock: ClockPort)`.
- Synchronous caller-UoW `install_legacy_index_in_uow` and `select_in_uow`
  methods with no repository-owned factory/transaction.
- Shared accepted accounting/receipt verifiers in `services/search/receipts.py`.
- The sole future migration `search_status_lifecycle_v1`, still based on
  `0022_owner_approval_evidence` only after its writer revalidates the then-current
  graph.

Before calling a repository method, any missing module/symbol, missing migration
head/table, fixture producer failure, route expiry, budget/source mismatch, or
receipt-store failure is an implementation dependency or fixture regression,
not behavioral RED for install/select. Once those prerequisites work, a failure
at the repository install/select assertion is the intended behavioral signal.
The authorized runtime command remains the blueprint's targeted pytest command;
it was not run here. Therefore the bounded-query listener is prepared evidence,
not a claim that those statements have already been observed. The runtime owner
must confirm the recorded trace assertions alongside the behavioral results;
there is no remaining source-independent page-boundary assertion to add.

## Interface questions and resolutions

No interface question remains open in this slice. Root resolved both unpublished
details during preparation:

- `SearchStatusSourceUnavailable` carries exactly one closed reason string as
  its sole exception argument; tests require `error.args == (reason,)`.
- A deliberately injected SQLite abort may propagate through SQLAlchemy's
  `DatabaseError` hierarchy. Tests do not catch arbitrary exceptions or relabel
  it as a source-unavailable result; they require the caller transaction to
  leave coverage `incomplete` and the legacy index empty.

New-operation writers, admission/CAS/ownership permits, producer integration,
route-removal lifecycle, cleanup/recovery, Gate B audit sources, owner consumer,
and the rest of the accepted matrix remain untouched and required. Freeze the
prepared test file at the hash above until the root-coordinated runtime lane.
