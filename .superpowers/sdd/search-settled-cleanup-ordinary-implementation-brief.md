# Settled search ordinary-cleanup repair — implementation release

2026-09-23. Root releases only Task 1 of
`search-settled-cleanup-production-blueprint.md` (SHA-256
`41fcf822450c214d27690c51520134f33669ee07503381b6d7a965e80970b47f`)
to the same `/root/search_settled_cleanup_implementation` author. This is an
implementation slice, not acceptance of the full cleanup repair or Phase 1.

## Ownership and constraints

Own production `apps/core/src/tuntun_core/services/search/route_authorization.py`
and tests `tests/integration/search/test_search_revocation.py`,
`tests/integration/search/test_search_route_persistence.py`, and
`tests/unit/privacy/test_route_receipts.py`. Do not edit the existing ordinary
close regression `tests/integration/search/test_search_receipts.py`; run it as an
independent acceptance test. Do not edit profile deletion, receipts, identity
repositories, migrations, or any other production/test path.

Before edits preserve each actual dirty-baseline owned file using apply_patch
under `.superpowers/sdd/search-settled-cleanup-ordinary-before/`, preserving its
repository-relative path. Verify byte equality and SHA-256 before source edits;
do not compare to HEAD or overwrite an existing before copy. All edits, reports,
diff artifacts and copies use apply_patch, not shell/Python writes.

Use the TDD and verification-before-completion skills. You own the sole existing
Python/SQL runtime lane until explicitly returned; root remains source-only.
Use `.venv/bin/python -m pytest`, the existing Ruff/mypy executables, and only
synthetic scratch SQLCipher fixtures. No uv sync/run, installations, Git writes,
network, installed database, native capture, providers, device, listener or VPN
operations. No child runtime owner. No changes to pending major-policy holds.

## Required behavior

Implement every Task 1 obligation in the production blueprint. Preserve settled
routes/receipts on ordinary close, consent revoke and privacy-turn revoke; retain
the public helper signature. Keep real proven-unsent release behavior, while
atomically deleting its exact consume marker with the route after proving the
actual claim shape. The already-released branch must verify the retained call
and marker shape rather than treating any finished reservation as sufficient.
Marker inconsistencies must raise an integrity error which the outer helper
does not swallow as merely not-proven-unsent. Validate canonical key/route
identity before deletion. Never delete arbitrary prefix matches or infer stale
marker expiry means removal is safe.

Add missing behavioral REDs before their production change: consumed-unsent
marker removal, settled consent/privacy retention, absent/stray claim failure,
rollback between marker and route removal, unrelated marker preservation,
rejected old-request replay and re-persisting the released authorization.
Use real service/SQLCipher sources where the existing integration tests do;
do not weaken source verification or retrofit fixtures to hide defects.
The answered/rejected close regression already has a root-reproduced genuine
RED (`search-settled-cleanup-root-red.md`), so do not repeat baseline preparation.

Run the union of the four named test modules using
`-m "not live_cloud and not reachy_hardware"`, plus Ruff and format checks on
changed files. Report setup failures distinctly from behavioral failures and
keep any existing warning/skip explicit. Propose additional targeted gates only
when imports or behavior require them. Profile-deletion integration remains
pending and must be stated; a green ordinary slice is not full repair acceptance.

## Deliverables

Write `.superpowers/sdd/search-settled-cleanup-ordinary-report.md` with baseline
hashes, exact RED/GREEN results and terminal handles, final hashes, commands,
known limitations and runtime return. Write the matching dirty-baseline patch
`.superpowers/sdd/search-settled-cleanup-ordinary-review.diff`. Freeze owned files
and return runtime when done; root will verify and review before accepting.
