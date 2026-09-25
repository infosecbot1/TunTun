# Revoked search accounting — genuine regression RED

2026-09-23. Full cleanup repair remains incomplete. No production change is
accepted by this diagnostic.

Root source inspection (`1ceafa`, `a6e708`) found that
`identity_repositories._close_and_settle_revoked_subject_provider_calls` invokes
`_settle_budget_reservation`, which marks a reservation settled/charged without
writing `cost_ledger`. `BudgetGuard._settle_locked` rejects that now-terminal
reservation, and `reconcile_turn` skips settled rows. The planned profile
finalizer must not reuse this shortcut as proof of booked settlement.

Root authored only
`tests/integration/search/test_search_revocation_accounting.py` (SHA-256
`c2a970e24f666f72906e3fd18f310adc018ca5f40e1e97ce9684ef413b90a5ef`).
It uses real scratch SQLCipher, authenticated BudgetGuard reservation/pricing,
actual route persist/consume, actual marked-sent/network-start writers and the
actual SqlProviderCallsRevocationPort. No happy-path accounting rows are seeded
directly. Both actual supported sent phases are parameterized.

The sole Python/SQL runtime owner,
`/root/search_settled_cleanup_implementation`, ran the frozen test at a safe
boundary and reported terminal command/chunk evidence:

```
.venv/bin/python -m pytest tests/integration/search/test_search_revocation_accounting.py -q -m "not live_cloud and not reachy_hardware"
chunk 9ba3ba; exit 1; 2 failed, 1 warning in 5.59s
```

Both cases reach reservation (`settled`, `finished`) and provider call
(`ambiguous`, `finished`), then fail the exact expected-cost-ledger assertion:
`len(snapshot["ledger"]) == 1`, with an empty ledger. This is a behavioral RED,
not fixture/setup failure. It is author-run evidence; root has not yet repeated
the runtime independently and remains source-only while that lane is owned.

Same persistence-preflight author is specifying the narrow authentic same-UoW
settlement correction and composition. No ledger synthesis, broad historical
repair, alternate audit policy or financial-data loss is authorized. Ordinary
cleanup implementation continues independently; this diagnostic does not add
accounting production paths to its current write authority.

## Root independent reproduction

After the ordinary author froze its files and returned the Python/SQL lane,
root independently ran the same frozen regression with `--tb=short`.
Session32625 (initial c15cb7, terminal a05c8b) exited1:
`2 failed, 1 warning in 1.24s`. Both cases fail at test line139 because the
actual ledger tuple is empty; all preceding terminal-state assertions pass.
The warning is the inherited LangChain pending deprecation. No setup failure,
skips, alternate fixture or production edit was involved. Session32625 is
terminal and must not be restarted or polled.

Current source-ready correction blueprint is
`search-settled-cleanup-production-blueprint.md`, SHA256
`84f43aeb27eb172f3fad2e8ce94694ac09f83a384ca630dbd2ffc5dc88200339`:
network-started calls remain nonterminal until the real BudgetGuard same-UoW
writer performs authenticated settlement and books the unique ledger. Historical
ledgerless terminal state fails verification rather than being silently repaired.
