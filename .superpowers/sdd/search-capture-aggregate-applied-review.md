# Same-owner capture aggregate: applied-source review

**Spec: ACCEPT. Quality: ACCEPT.** The applied five-file slice preserves the independently reviewed `a05c5c7ebdd4bced145d143219dec79ac62f63b2789e240aade4cd9686420c21` proposal, with only the documented fixture re-export and formatter successors. No actionable source defect found. This clears the source gate for ROOT's bounded native witness; it is not a native result.

## Independent reconstruction

Read complete current source for all five files and the complete pinned proposal. Read both beforeimages and all five `.expected` files under `/private/tmp/tuntun-search-aggregate.Q8yApw`, then independently compared plain source strings in JavaScript:

- New aggregate `.expected` equals the complete first proposal Python block exactly (21,905 characters).
- Native witness `.expected` equals the complete second proposal Python block exactly (5,232 characters).
- Unit `.expected` equals the complete third block after only replacing its `model` import with the explanatory re-export comment and `model as model` (14,701 characters).
- Independently applying all five exact integration hunks to the two beforeimages reconstructs both complete expected files exactly: custody 20,930 → 21,140 characters; support 106,753 → 107,370 characters. No other baseline bytes are changed.

Read the complete `diff -u` of every expected file against current source. Custody is byte-identical. The other four diffs contain only layouts: aggregate collection predicates/call wrapping; support's two phase sets split across lines; native witness tuple/SQL-call wrapping; unit list/tuple/call wrapping and blank line before the fixture re-export. No SQL text/parameters, predicate, exception, task role, assertion, scope or ordering changed. This independent reconstruction does not rely only on ROOT's AST result.

## Final inspected source pins

| File | SHA-256 | Characters |
|---|---|---:|
| `tests/fixtures/owner_search_capture.py` | `a3433dc72911622f7922e8d6891379c0e15f28fd5a8b5d55be14d17732d9e510` | 22,459 |
| `tests/fixtures/owner_lockout_custody.py` | `329785fb93eec278db381f679fceec5d110ec656f77d3b96f3f2737c64b5db97` | 21,140 |
| `tests/owner_lockout_support.py` | `06f6850fa97450e1c852e9872b4bb430363299ef4923c2ad462d8eeb093ae5c8` | 107,398 |
| `tests/unit/test_owner_search_capture_control.py` | `dde5d12eb82ceb6342ae04bad82cb87c183735faada19ebe1861b2758466d68b` | 14,736 |
| `tests/integration/storage/test_owner_search_capture_accepted.py` | `adf1b1c5f35d1345ff090ad6808d3eafed2bd025ae404a4af9d07d56e1d3833f` | 5,419 |

## Successor and retained contract

The explicit `from tests.unit.test_search_process_custody_control import model as model` re-exports the exact existing pytest fixture object. It changes neither fixture behavior nor ownership, creates no copy, and leaves test-function fixture parameters unchanged. The explanatory comment accurately describes its purpose. Static/style corrections do not authorize a runtime substitution.

The applied source retains the complete reviewed contract: aggregate registration before the existing main engine, binding after unchanged identity-base setup, same factory/process/guard/services/clock/key identities, pre-await root and per-instance observers, real closer, independently retained child tasks with exact structured results, legitimate dual-role budget task, sticky fallback/notification errors and retired tracker proof. Its proof-only gate precedes the untouched owner native tail. Existing branches, process-only rejection, factory shutdown, engine disposal, native observer undo, held-lease unlink/release and final custody removal are preserved by exact full-file reconstruction.

The accepted singleton remains one canonical worker with builtin SQL readbacks and unchanged seeded adult/owner/count assertions. Actual BudgetGuard reconciliation and global original/native observation remain required. Synthetic upstream identity and existing synthetic Reachy safety input retain their explicit non-authentication/non-robot provenance. The unit graph remains a manufactured no-native predicate control that cannot pass the complete lifecycle gate. No full operation record, permit, handoff, receipt or new native owner was added.

## Verification provenance

ROOT reports test-first RED `4829f6` with 16 missing-module ImportErrors reached inside test bodies, no collection failure; GREEN `8fa8d7` with 40 passed; initial static findings `9361bc` followed by Ruff `c654fc0` and AST `d781960`. This source review does not independently audit those terminal artifacts or infer actual native drainage from the unit pass count. The inspected preservation script compares complete expected/current Python ASTs; this reviewer read it as text and did not run it.

At this review's gate, the new accepted native witness has not been claimed successful. ROOT alone may run that exact singleton under the established supervision and must inspect its terminal fixture outcome. No broader native suite, full interrupted-search/Gate B producer, installed/home playtest or full Phase 1 acceptance follows.

Reviewer performed read-only shell/source/hash/diff inspection, plain JavaScript string reconstruction, and this Markdown write only. No Python/import/test/static/native execution, Python edit, Git operation, network access or cleanup was performed.
