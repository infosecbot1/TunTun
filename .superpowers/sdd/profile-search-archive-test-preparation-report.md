# Profile-search archive content — source-only regression preparation

Date: 2026-09-23

Status: source-prepared and frozen for later coordinated runtime verification. This is not a RED, GREEN, deletion, backup, acceptance, or home-readiness claim.

## Changed scenario and helper inventory

- Extended `test_startup_reconciliation_finishes_delete_after_process_kill_boundaries` for every existing value in `_DELETE_CRASH_BOUNDARIES`.
- Extended `test_startup_reconciliation_adopts_post_deletion_creating_row_after_begin_create_crash`.
- Added one frozen proof record for the exact route, turn, attempt, reservation, provider call, settlement, and canonical route/receipt keys. Accounting crosses the UoW boundary only as a plain immutable tuple of three complete row tuples, so repository-facade result ownership cannot change its comparison type.
- Added `_persist_settled_target_search`, which creates one genuine target-owned terminal search chain before deletion.
- Added `_read_settled_search_accounting`, which fully consumes each query and returns only frozen tuples, never a cursor or driver result.
- Extended `_assert_archives_cannot_resurrect_profile` to verify the decrypted scratch snapshot through a real SQLCipher engine, while preserving active-profile exclusion and all pre-delete archive physical-absence assertions.

Both post-delete archive paths now require:

1. zero `runtime_settings` rows at the exact target `search.route.authorization.<id>` key;
2. zero `runtime_settings` rows at the canonical `search.receipt.<turn-id>` key;
3. zero exact `search.route.consume` marker rows for the route/attempt pair;
4. the exact reservation, provider-call, and unique cost-ledger rows to equal their pre-delete settled tuples byte-for-byte.

## Authentic producer binding

The local fixture chain uses the target route returned by `_seed_deletion_inventory` for the actual household, subject, authority generation, session, consent, and privacy generations. It uses the same `_task1_test_keys()` material as `_sql_profile_deletion_service`.

The chain is produced through:

- `build_test_budget_guard` and `BudgetGuard.reserve`;
- `SqlSearchRouteAuthorizations.persist_issued_in_uow` and `consume_for_adapter_in_uow`;
- `BudgetGuard.mark_sent`;
- `ProviderCallRepository.mark_network_invocation_starting` and `finish`;
- signed `BudgetEvidenceService.attest_provider_usage`;
- `BudgetGuard.settle`;
- `ControlledSearchReceiptStore.record` using the lifecycle receipt root/key.

The existing `_search_receipt_draft` producer is reused unchanged. The shared `_settled_route` helper could not be reused because it creates unrelated random household, subject, and session ownership. The shared `_store` helper could not be reused because it binds a separate hard-coded receipt commitment root/key rather than the lifecycle deletion fixture's synthetic key configuration. No raw happy-path reservation, provider-call, ledger, route, marker, or receipt row is fabricated.

## Exact prerequisites for runtime ownership

- Production target-search destruction must remove the owned route key, canonical SearchReceipt key, and exact consume marker without deleting or mutating terminal accounting evidence.
- Profile-deletion source-integrity validation must be wired into fresh deletion and reconciliation before post-delete archive creation/adoption.
- The shared lifecycle deletion factory must continue exposing the actual accounting repositories required by the real producers.
- After those dependencies exist, the runtime owner must first verify the intended pre-fix behavioral assertion failure, then verify GREEN across all existing process-kill parameters and the crash-adopted archive path.

Interface questions: none. The current concrete producer, key, receipt, backup-verification, and SQLCipher-engine interfaces were sufficient.

## Provenance

- Dirty-before source and immutable before-copy SHA-256: `a09d37d0967174f8626398ebdaaf2bd255772a7ea2308477d6fbf57ad15e3a12`
- Prepared source SHA-256: `2059af3497456afae5b455bb0743fb4c3aa7f74c59bb7fc3e6db9ba72e8919af`
- Exact dirty-before diff SHA-256: `98acc34a617c98bfc8c9bec631b904b95302e24c9d96fcaa3b9c5a3ece6de6b5`

Paths:

- `tests/integration/data_lifecycle/test_delete_backup_no_resurrection.py`
- `.superpowers/sdd/profile-search-archive-before/test_delete_backup_no_resurrection.py`
- `.superpowers/sdd/profile-search-archive-test-preparation.diff`

Only shell reads, `rg`, SHA-256 hashing, and read-only dirty-before diffs were used. Per the preparation boundary, no Python/application imports, test collection or execution, SQL execution, static checks, Node, Git, install, network, device, credential, external-service, or production-state action was performed.
