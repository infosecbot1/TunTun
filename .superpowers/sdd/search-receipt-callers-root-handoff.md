# Original receipt caller migration — root transfer

2026-09-23. Existing B2+C caller migration, not a new design or acceptance waiver.

Root completed source review of all 833 patch lines across 592a5b, 4d0781 and
11e9c6, and the complete preparation report in 26ebdb. Hash verification6d4731:

- Patch: `afe95f9c7492457026f3565971cd5c537557e2f6042e430977fbaed0f9078adb`.
- Report: `dbfd5cdb9cdde656e53bd3b0dcb4a614a7e30f94cace7a2f10888cfefad7014b`.
- Actual target and original before-image both:
  `3ae4766f24a28c10115d76a497c608c4e868c490755a48c6482201ca67a2ddc0`.

The sole writer `/root/answer_path_implementation` may now apply the prepared
patch to `tests/integration/search/test_search_receipts.py`, after its current
runtime reaches a safe terminal boundary and after rechecking the original
target hash. Preserve the existing before-image; apply with apply_patch. Source
and all runtime ownership of this target now transfer to the writer. Root and
other preparers remain source-only. The preparer's two artifacts are frozen.

All nine original tests and both ordinary-close decisions remain obligations.
The shared `_settled_route` bytes and `_draft`/`_excerpt` semantics remain intact.
Mandatory store ownership and sealed record/resume migrate the existing API;
there is no implicit receipt adoption or optional owner fallback. Preserve exact
SQL/native original, commit/full-exit/ack, finance, route, source/private-text,
expiry, changed-input, idempotency and signature assertions.

Initial whole-module gate:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_receipts.py --tb=short
```

Fix preparation/fixture/import mistakes without calling them behavioral RED.
Preserve genuine pending-recovery/cleanup failures: ordinary-close success is
still required, not a catch-and-pass/skip/xfail or permission to fake retirement.
The genuine first-pass finished-unsettled preflight now expects the actual
`accounting_unavailable` boundary; final-write usage corruption still requires
`search_receipt_terminal_settlement`.

The three direct downstream `_store` importers and pending-reconciliation helper
consumer remain affected migration/regression obligations. This transfer neither
releases those source edits nor validates them. Their separate source map is in
preparation. Preserve the current D and manual-selection major-design holds,
all remaining integration/static/independent review/root verification gates, and
all standing Git/external/installed-state/robot/VPN restrictions.

This is a source transfer, not a runtime pass or final B2+C/Phase1 acceptance.
