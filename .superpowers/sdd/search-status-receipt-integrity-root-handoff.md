# Receipt integrity12 — explicit root source/runtime transfer

2026-09-23. Root has fully read the frozen247-line test8cc0b1 and report84c84b.
Fresh hashesd7d36f match the preparer handback:

- tests/integration/search/test_search_status_receipt_integrity.py:
  0a355bc86e35c9102632730b17df08a8a7f42e553fe97c9f6a0bc6711ad5d3d0
- .superpowers/sdd/search-status-receipt-integrity-preparation-report.md:
  34d6056697379f7368c135690742b354f48c2012d201dfcdca5d74bf1918b6dd
- reused signing helpers remainab421f28a09176ea74dc05255a3139f87ac2ed202c55e8e7ea15df160176c584.

Root inspected genuine signing helpers in fullac4907/377893, whole-table
snapshot7e8f47, SQL observerb82829, general receipt verifiere69534 and actual
repository exception/target anchors22970a. The HMAC faults alter only one
digest, remain structurally canonical, and require genuine ordinary finance
proof before actual store rejection. Source faults are deliberate private SQL
corruption after real committed delivery loss, never positive authority setup.

TRANSFER/ACTIVATE the new integrity module to /root/answer_path_implementation.
That agent now owns all test edits/import/collection/execution/statics for it,
and must capture this exact transferred before-image and final delta/manifest.
The preparer is stopped and no longer owns it. This does not transfer any
runtime to root or another peer, and no other held draft is released.

Next appropriate staged command, after any current handle is terminal:
.venv/bin/pytest -q tests/integration/search/test_search_status_receipt_integrity.py --tb=short

Exactly12 cases: both receipt decisions times missing receipt, source/result
HMAC corruption, missing index, changed current revision, missing route source.
No-repair/effects, native read exit/rollback, original commit and authentic cursor
assertions are required. Classify actual failures before fixes; source-only
preparation is neither RED nor GREEN. Ruff/import ordering may be corrected by
the sole writer with disclosure; no weakening or skips.

This adds bounded integrity evidence, not full C/production identity/probe/D or
Phase1 acceptance. All other original fault/race/caller/final review requirements
and standing holds remain mandatory.
