# Accounting receipt callers — isolated source preparation

2026-09-23. Continue the existing B2+C affected caller migration in parallel with
the sole runtime writer. This is existing verifier-test integration, not a new
identity policy or permission to weaken completion requirements.

## Scope and holds

Target `tests/integration/search/test_search_accounting_verification.py` remains
UNCHANGED while preparing. Its observed original SHA-256 is
`ee9eb656824fce4967cc7ae01e0d9e11550e8194b4684f90d39826d5a2abd28e`.
The preparer may author ONLY new artifacts:

- `.superpowers/sdd/search-accounting-callers-prepared.patch` (unapplied apply_patch delta);
- `.superpowers/sdd/search-accounting-callers-preparation-report.md`.

No edits to target, imported helpers, production, ledgers or other files. No
Python/import/collect/tests/SQL/statics/process actions, Git writes/new worktrees,
network/install/installed DB/credentials/native capture/robot/VPN, or children.
Use apply_patch for artifact edits. Root and preparer remain source-only;
`/root/answer_path_implementation` alone owns runtime. Prepared patch is HELD
until root review and explicit transfer.

## Required source and contracts

Read the whole target and
`search-receipt-downstream-callers-source-map.md` (hash
`088ae9572886cdfd82ff8cfa13b564c9896aeb4947601100b43b5f15db0df14f`),
the existing answer-path implementation brief and receipt root adjudication/
signing amendment. Read current actual ownership/reserve/route/lifetime/validation/
receipt helpers before using them. TDD/testing-anti-patterns apply; no runtime
RED/GREEN claim during preparation.

Original receipt module is concurrently being migrated under its reviewed
`search-receipt-callers-root-handoff.md`; rely only on the explicit mandatory
store/record interfaces and unchanged `_draft`, `_excerpt`, `_settled_route`
semantics. Do not edit those helpers or add optional compatibility authority.

## Migration requirements

Preserve all eighteen named test families and every parameter, exact original
stage/outcome, error-reason intent, immutable result, nonexact primitive rejection,
signed finance, full-source timestamp/route binding, TEMP corruption, read-only
and byte-equality assertions listed in map section3. Route-less/denied cases
must remain route-less/denied, not replaced by a settled success fixture.

Owned installed route production must genuinely reserve and bind route/current/
index using actual permits and commit/full-exit/ack. Receipt production must keep
that same actual owner alive in the TEST task through ANSWERING, first-pass and
validation fencing, actual sealed preparation and record/exit/ack. Do not retrofit
an old unowned route or return a naked store after its body owner exits. An async
context manager invoked by each test is appropriate; entering in pytest's fixture
task and silently transferring ownership/teardown is not. Reuse genuine bounded
repository helpers where appropriate: they prove owned storage/finance, not
authenticated speaker or full route policy. Do not add fake identity/probe/privacy
provenance to obtain a receipt-store test. Preserve original 11/7/1 usage and charge
comparisons wherever asserted.

Only genuinely succeeded/settled chains can obtain a valid receipt permit. Failed,
cancelled, ambiguous or unsettled cases must reject at real validation/preparation
with the intended source-proof reason, not constructor/ownership errors. For
historical receipt tests create/ack the authentic receipt BEFORE advancing120days
and deleting current policy; read old proof without preparing new authority.

Keep the original compatible August clock/catalog if feasible. If adapting to
September fixtures, derive an explicitly WRONG month instead of reusing literal
September as a now-valid corruption; preserve canonical/future/malformed temporal
negative semantics. Document any equivalent fixture correction precisely.

Add all four status tables to rollback/no-write snapshots without dropping any
old finance/runtime/idempotency evidence. Different-household/request-reuse cases
may use genuine separate owners; never delete current slots or receipts to permit
a second owner. Lifetime-only drainage must not claim durable D cleanup or final
retirement. No production D change, skip/xfail/catch-pass or weakened assertion.

If an honest recipe requires another file or missing authority, report the exact
dependency rather than inventing it or broadening scope.

## Handback

Read back all patch/report lines. Include exact test/parameter/assertion mapping,
source hashes, shared-helper assumptions, full intended command
`.venv/bin/pytest -q tests/integration/search/test_search_accounting_verification.py --tb=short`,
and unfulfilled prerequisites. Verify actual target unchanged. Freeze and return
artifact hashes. Root reviews; only writer applies, fixes preparation defects,
and executes after explicit transfer. No broad acceptance claim.
