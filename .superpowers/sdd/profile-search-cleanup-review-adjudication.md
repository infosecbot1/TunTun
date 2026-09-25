# Profile-search cleanup review adjudication and correction brief

2026-09-23. Minor internal error-contract repair under delegated design authority.
Root fully read independent review0844da3a (c4936e), final author report1e824668
(5ea4cc), and inspected actual coordinator/finalizer/graph1aab22,46fa71,5ea4cc,
149098. HEAD remains f779ee8; index empty149098. This is not full acceptance.

## Adjudication

Accept the one Important finding: finalizer at data_lifecycle.py2859 runs first
as required, but malformed bound search route parsing or route/call mismatch
raises RuntimeError(provider_route_authority_metadata_corrupt) before the shared
graph classifier. Both target and unrelated search rows are validated before
the finalizer subject filter. The brief requires the four approved pending
reasons for malformed/missing/mixed/unassignable search sources. Rollback alone
does not close that error contract. Frozen accounting itself is not defective
for returning its generic error, and remains out of edit scope.

## Narrow implementation and proof

Same author owns ONLY:
- apps/core/src/tuntun_core/services/search/route_authorization.py
- apps/core/src/tuntun_core/adapters/sqlcipher/data_lifecycle.py
- tests/integration/data_lifecycle/test_export_delete.py
- tests/integration/data_lifecycle/test_profile_search_integrity.py if needed.

Capture these exact frozen before-images under profile-search-review-fix-before/
with apply_patch and authenticate before editing. Original diff e6619357,
complete package cf161b74, immutable review-input report83d2648e, original
20-file manifest a72f491f and report1e824668 remain unchanged. Corrections get
separate diff/report/final-manifest artifacts, never overwrite original evidence.

Keep authentic provider finalization first. At the integration boundary, when
the exact generic provider-route-authority-metadata failure occurs, run the same
read-only search graph validation to diagnose demonstrated search corruption;
if that graph is healthy, re-raise the original exception unchanged. Expose a
small public graph-integrity-only helper if needed: do not use the cleanup-
complete check, since valid retained target routes are expected before cleanup.
Do not broadly translate RuntimeError, accounting/quarantine/settlement failures,
or fake successful finalization. No nested UoW or writes during diagnosis.
Preserve subsequent exact destruction and cleanup-complete validation order.

Inspect cases where a bound call exists but its marker/receipt is missing:
classification must not rely on a surviving marker to notice corrupt call-bound
search sources. If this requires a narrow strengthening of the shared read-only
graph validator, stay within its existing source-integrity contract and prove it.
Do not invent source ownership, purge rows or mutate the frozen finalizer.

TDD: first reproduce actual wrong exception in real full-service cases using
authentic reserve/consume/settle chain and SQL-valid malformed route JSON.
Cover target and unrelated malformed bound route, route/call binding mismatch,
and cascade/non-cascade. Include missing-marker/receipt composition as needed
to prevent marker-dependent blind spots. Assert exact pending reason/class,
job open, complete destruction-UoW state unchanged, accepted session precommit.
Prove healthy search graph does NOT mask a real non-search provider metadata
failure; retain existing accounting/quarantine errors and exact rollback tests.
Use real persisted setup for metadata tests, no fake finalizer positive claim.
Do not weaken accepted assertions or claim setup errors as intended RED.

Run focused RED/GREEN, affected integrity/service/transaction/pending/archive
and accounting gates, Ruff and mypy on changed production paths. Author's
614-pass combined gate and108-pass exact archive rerun remain historical
pre-correction evidence, not proof of the new source. Freeze delta and final
20-path manifest; report exact terminal handles and return sole runtime for root
verification and same independent reviewer correction review.

## Ownership / holds

Explicit dispatch grants same author sole Python/SQL using existing .venv and
synthetic scratch SQLCipher only. Root source-only; typing reviewer source-only;
typing implementer waits. No prepared future SearchStatus test collection.
No Git writes, installs/sync/downloads/network/installedDB/Keychain/nativecapture/
browser/listener/provider/robot/VPN/commissioning or major policy changes.
All writes/copies/reports/diffs via apply_patch. Preserve dirty worktree.
Do not restart a live handle after observation timeout; poll its exact handle.

