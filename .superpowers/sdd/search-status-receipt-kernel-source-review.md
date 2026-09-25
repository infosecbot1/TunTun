# Receipt kernel extraction and predecessor fixture — bounded source review

2026-09-23. No concrete source finding within this slice. This is a source-only
comparison, not runtime verification, full B2+C review, independent final
acceptance or a release decision. The main writer remains sole runtime owner;
all existing holds remain. The transferred financial-drift test/report were not
edited. Only this new report was written.

## Extracted signing semantics

Read the complete original `ControlledSearchReceiptStore._build_receipt` at
`.superpowers/sdd/search-status-answer-path-before.oPuPtU/apps/core/src/tuntun_core/services/search/receipts.py:817`
and the complete current wrapper/kernel at
`apps/core/src/tuntun_core/services/search/receipts.py:1154` and `:1165`.
The extraction preserves every input and output mapping:

- Source-set canonical body retains schema, route UUID, turn UUID, complete
  first-pass response commitment and the complete ordered excerpt tuple with
  the same `model_dump(mode="python")` calls.
- Result canonical body retains schema, route/turn UUIDs, complete first-pass
  commitment, freshly produced source-set commitment, complete answer and
  decision. No tuple sorting, dropped defaults or encoding replacement appears.
- Both HMAC purpose strings and the UUID5 receipt name are unchanged (current
  `receipts.py:62`, original `:51`). The wrapper passes its identical configured
  root/key ID as explicit keyword arguments; the same `commit_private` function
  produces both commitments. That function still validates the exact 32-byte
  root and constructs the same strict Commitment contract
  (`packages/contracts/src/tuntun_contracts/commitments.py:8`, `:27`).
- SearchReceipt fields are unchanged: deterministic UUID, singleton route and
  reservation/ledger tuples, turn, controlled mode, provider/review, source and
  citation counts, pass_count=1, request/source/result commitments, charge,
  decision and actual settlement occurred_at.

The pure function performs no SQL, clock read, UUID4 generation, source lookup
or ownership operation. Its documentation explicitly grants no verification or
write authority. The current store's only wrapper callers are preparation at
`receipts.py:938` and verified rebuild at `:994`; the actual record callback
claims and verifies absence/rebuild before calling the strict insert at `:1022`.
The extraction therefore does not create an installed-schema bypass at any
observed production callsite.

## Predecessor fixture fence and provenance

Read the complete `_predecessor_receipt` at
`tests/integration/search/test_search_status_persistence.py:209`, its sole call
at `:476`, and the complete `_receipt_draft`, `_prepare_route` and
`_create_legacy_sources` helpers. The fixture has these explicit properties:

- The scratch database fixture migrates only to
  `0022_owner_approval_evidence` at `:133`. Inside the SAME synchronous write
  callback, before route verification/signing/insertion, `_predecessor_receipt`
  requires exactly that single alembic version row at `:220` and no
  `search_status_%` table at `:221`. There is no fallback for an installed
  ownership schema and no flag to bypass these checks.
- It reopens the canonical persisted route with the genuine
  `_require_issued_route_source_in_uow`, then requires complete canonical route
  equality at `:224`. The shared route helper (`route_authorization.py:1519`)
  requires the actual source and exact route UUID.
- It runs `_require_controlled_result_shape` at `:226` and the actual
  `_require_terminal_settlement` at `:227`, in the same callback/snapshot. The
  latter (`receipts.py:1259`) calls genuine search accounting and requires settled,
  finished, succeeded finance plus actual provider-call/ledger/charge/time.
  It does not accept a fixture-created settlement DTO as verification.
- The surrounding recipe uses the real prepared reservation kernel, real route
  insertion/consumption, mark_sent, network-invocation marker, signed provider
  usage, ProviderCallRepository.finish and BudgetGuard.settle before receipt
  creation (`test_search_status_persistence.py:292` through `:476`). It looks up
  the actual ledger UUID. The receipt uses the same unchanged shared signer with
  the fixture's existing `_RECEIPT_ROOT` and `_RECEIPT_KEY_ID`; no fabricated
  persisted receipt or outcome is supplied.
- It calls `_insert_receipt_in_uow` at `:230`, which performs a plain INSERT and
  requires rowcount=1 (`receipts.py:1317`). There is no INSERT OR IGNORE, existing
  source adoption, UPSERT or index/current repair. The original UoW commits and
  fully leaves its context before the strict canonical result parser returns.

## Callsite inventory

Read-only `rg` inventory across `apps`, `packages`, and `tests` found:

| Symbol | Observed callsites |
| --- | --- |
| `_build_search_receipt` | Store wrapper `receipts.py:1159`; predecessor helper `test_search_status_persistence.py:228` |
| `_insert_receipt_in_uow` | Owned store record callback `receipts.py:1022`; predecessor helper `test_search_status_persistence.py:230` |
| `_predecessor_receipt` | Only `_create_legacy_sources`, `test_search_status_persistence.py:476` |

The names also occur at their definitions/imports. Other `_build_receipt`
matches belong to unrelated privacy/provider receipt classes.

The legacy-source creator's callers were inspected at persistence-test lines
756, 796, 840, 878, 942, 976, 1028, 1072, 1152, 1245, 1293, 1337, 1386, 1439,
1498, 1571, 1658, 1953, 2089 and 2214. Their source creation precedes each
`migrate_to_head`; the `installed_source` fixture at `:1654` also creates history
before migrating and installing. No caller was found using this receipt helper
after installation. Direct fixture guards independently reject such a call.

## Observed versions and limitations

These are exact observed SHA-256 values, not a final freeze of files being
edited by the writer:

```text
8e1103cf1ff52070409a1343df82eb05f4409a086eaf338394c1196948afe104  apps/core/src/tuntun_core/services/search/receipts.py
68c16335e9f9aa1e4afdf6b3e1915a5370beb278300eca3fdedad2bdce2983a5  .superpowers/sdd/search-status-answer-path-before.oPuPtU/apps/core/src/tuntun_core/services/search/receipts.py
1bb4b27139eef57b7e5d319d62943cfca6ac226a1005d81c5e3aa63e3afd78a3  tests/integration/search/test_search_status_persistence.py
5433ab318e4cee33811437e9a9d149cc14b1c05f36c23b52f47a885da065dcba  apps/core/src/tuntun_core/services/search/route_authorization.py
812bc39bffbad7a0a18cad04fb5b3de29ccc9c93f2025ac05af9fff2ee7f19e6  packages/contracts/src/tuntun_contracts/commitments.py
```

The complete selected functions and inventoried callsite contexts were read;
no Python, import, collection, SQL, tests, static checks, network, installed
environment access, Git writes, children or process action occurred. This review
does not claim executed byte-for-byte equivalence, successful fixture execution,
all callers migrated, cleanup correctness, full answer-path acceptance or Phase1.
Any subsequent writer changes require their own final review/verification.
