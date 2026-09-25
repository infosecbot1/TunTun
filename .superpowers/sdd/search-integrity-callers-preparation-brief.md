# Profile search integrity callers — isolated source preparation

2026-09-23. Existing B2+C dependent verifier caller migration; source preparation
only. Read the full downstream map
`search-receipt-downstream-callers-source-map.md` SHA-256
`088ae9572886cdfd82ff8cfa13b564c9896aeb4947601100b43b5f15db0df14f`,
especially sections2/4/7, the full target, existing answer-path implementation
brief and adopted receipt retry root adjudication/signing amendment. Read actual
current helpers/production contracts before using them. TDD/testing-anti-patterns
applies, but source preparation cannot claim RED/GREEN.

Target `tests/integration/data_lifecycle/test_profile_search_integrity.py` must
remain UNCHANGED during preparation. Original SHA-256:
`6ed1d806c61d7e95d2af8b533a953bc7805f9a9952924e9e0384a3f18bebc305`.
Author ONLY new artifacts with apply_patch:

- `.superpowers/sdd/search-integrity-callers-prepared.patch` (unapplied target-only delta);
- `.superpowers/sdd/search-integrity-callers-preparation-report.md`.

No changes to importable target/helpers/production/ledgers or any other file.
No Python/import/collection/SQL/tests/statics/process actions/children, Git writes/
worktrees, network/install/installed DB/credentials/Keychain/native capture/robot/
VPN. Root and preparer are SOURCE ONLY; `/root/answer_path_implementation` retains
sole runtime. Patch is HELD until root review and explicit writer transfer.

Migrate every existing integrity family and parameter in map section4, preserving
all exact source-integrity reasons, rowcounts, orphan/mixed/missing/expired-marker
corruptions, target/unrelated scope, source bytes and read-only trace assertions.
Do not substitute constructor/owner errors for intended integrity failures. Keep
both empty/classifier families. Add all four status tables to source/no-write
snapshots without deleting any existing category or changing nonempty checks to
empty permitted values. Existing `_settled_route`, `_draft`, `_excerpt` shared
helper definitions are held unchanged; do not edit them or depend on another
preparer's accounting patch. Receipt module migration now belongs to writer.

Use actual installed-schema owned reservation/route/current/index, authentic
consumer/call/signed usage/settlement and real same-owner sealed receipt where
required, with commit/full-exit/ack. Route-only and unconsumed cases stop at their
actual requested stage and prove receipt/marker/call/ledger absence as applicable.
Real lifetime must remain in the calling test task through all writes; never
retrofit an unowned route, directly seed status rows, return a writeable owner
after closing it, or add optional-authority compatibility helpers.

These are bounded repository/source-integrity tests, not policy/speaker/provider
permission tests. Existing genuine repository-owned helpers may be reused as
labeled bounded evidence. Do not build a fake identity/probe/privacy stack or
re-register sealed factory facades to produce two mixed-source chains. Distinct
household/turn chains can use separate genuine repository owners with the SAME
factory/clock/evidence; never delete current pointers/receipt sources to admit a
replacement. If the existing helper does not support the needed authentic chain,
report its concrete prerequisite instead of weakening the evidence.

After actual receipt acknowledgment, corruption/read-only checks must not perform
new positive status writes against the corrupted sources. Lifetime-only resource
drainage is not D cleanup success/retirement. This migration does not authorize
profile deletion/source-removal projection repair, D design, predecessor fallback,
skip/xfail/catch-pass or any broader semantic change.

Hand back full patch and report readback, all original tests/parameters/assertion
mapping, original unchanged target hash and current helper/source hashes, exact
known prerequisites and intended whole-module command:
`.venv/bin/pytest -q tests/integration/data_lifecycle/test_profile_search_integrity.py --tb=short`.
Freeze artifacts and stop. Only writer applies and runs after root transfer.
