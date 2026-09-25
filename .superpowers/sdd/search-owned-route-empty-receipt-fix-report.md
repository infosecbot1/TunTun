# Owned no-cursor receipt exclusion: implementation report

Status: DONE for this bounded two-file correction. Production/test files and this report/diff are frozen for root independent re-review. Full Phase 1 remains incomplete.

## Implemented behavior

`_route_removal_capture` now checks for any `runtime_settings` row at the exact admitted turn's canonical receipt key in its zero-route/no-cursor branch. Presence raises the existing `SearchStatusSourceUnavailable("coverage_mismatch")` before capture retention/sealing. The change is the exact approved predicate, formatted as nine added lines (the dispatch called it ten). It uses existing `_RECEIPT_PREFIX`, `_read_one` and `_require`; no parsing, deletion, new authority, schema or policy change.

Added one two-case parametrized integration test for genuine never-started and rolled-back-start admissions. It uses the actual `_owner`, `_request` cleanup task, real native originals and empty citation manager. The only corruption inserted is a JSON-valid but unsupported negative orphan receipt `{}` at the admitted turn's key. No positive permit/candidate/native outcome is fabricated.

## Files and hashes

| File | Before SHA256 | Final SHA256 |
| --- | --- | --- |
| apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py | 00c8542dfc95e0126dceb4ed7bf9ed024e74f82a624ffa079ab413b1eb7f2370 | 1362c0a48437705f81420f73b2054f54eb819ae732ce69f8c22f979db29271b3 |
| tests/integration/search/test_search_owned_route_empty_released.py | dc763325f8d8effc62e1003b8deb1d5e84c343fe747fdec65d2142c10abcf7e6 | 6c02bcec8aab08d343fa63242aac2e4e91264eb461228d3844ace6ce66447b7c |

Exact before-images and manifest: `.superpowers/sdd/search-owned-route-empty-receipt-fix-before/`, preserving both relative paths. Their SHA256 values were independently read back and matched before edits (terminal 4e0ac2).
Exact complete before-relative unified diff: `.superpowers/sdd/search-owned-route-empty-receipt-fix.diff`.
No other production/test source was changed. Existing positive empty and already-released tests are unchanged.

## TDD commands and evidence

Working directory for every command:
`/Users/smishra9/Applications/funProj/Projec_TunTun/Project_TunTun/.worktrees/live-cloud-production-composition`.

Focused command (used for initial fixture diagnosis, true RED, initial GREEN and final formatted GREEN):

```sh
.venv/bin/pytest -q tests/integration/search/test_search_owned_route_empty_released.py::test_owned_no_cursor_orphan_receipt_rejects_empty_capture --tb=short -m 'not live_cloud and not reachy_hardware'
```

| Run | Session | Terminal chunk | Exit | Result |
| --- | --- | --- | --- | --- |
| Initial fixture diagnosis, production unchanged | 10626 | 124e3c | 1 | 2 failed, 1 warning, 0.93s |
| Behavioral RED, production unchanged | 20034 | 202024 | 1 | 2 failed, 1 warning, 0.88s |
| Initial focused GREEN after predicate | 86049 | bd2224 | 0 | 2 passed, 1 warning, 0.78s |
| Combined seven-module GREEN | 58693 | f7e3d0 | 0 | 78 passed, 1 warning, 43.48s |
| Final focused GREEN after formatting | 41191 | b307a8 | 0 | 2 passed, 1 warning, 0.96s |

The initial run is **not** claimed as behavioral RED. Both cases failed at fixture insertion with `CHECK constraint failed: json_valid(value_json)`. The packet's `"not-json"` payload was corrected to `"{}"` without changing any assertion. Root explicitly confirmed the correction in scope. This is the only behavioral-code deviation from the packet.

The next run reached exactly the intended assertion in both stages:

```text
AssertionError: orphan receipt was classified as empty: ['checked_empty']
assert ['checked_empty'] == ['rolled_back']
```

Native rollback, full release and complete SQL snapshot equality had already passed before this assertion. Production was still unchanged. Root received the exact terminal RED before the predicate was applied.

The final GREEN proves the actual capture exception is `SearchStatusSourceUnavailable` with `reason == "coverage_mismatch"`, propagated as the identical object through route cleanup and settlement. Capture starts but is never stored, sealed or claimed; candidate remains absent. Acknowledgement is genuine `rolled_back`, never `checked_empty`.

Combined scoped command:

```sh
.venv/bin/pytest -q tests/integration/search/test_search_route_persistence.py tests/integration/search/test_search_owned_route_entry_faults.py tests/integration/search/test_search_owned_route_capture_authority.py tests/integration/search/test_search_owned_route_delivery.py tests/integration/search/test_search_owned_route_empty_released.py tests/integration/search/test_search_owned_route_candidate_gap.py tests/integration/search/test_search_owned_route_preservation.py --tb=short -m 'not live_cloud and not reachy_hardware'
```

This covers all seven requested modules, including the original three positive empty cases, two already-released cases, preservation, candidate gaps, native entry faults, authority and delivery. The combined pass preceded Ruff's two layout-only test adjustments; the final focused two-case pass verified the final formatted test bytes. No semantic change followed combined GREEN.

## Native release and mutation evidence

Both new cases assert exactly one cleanup original and factory/route invocation owned by the actual `cleanup.owner`. The worker sees a genuinely active matching transaction ID. At return, the real original reports `rolled_back`, `exit_complete is True`, `terminal_release_complete is True`, and no retained native task owner or synchronous UoW.

Every user table is snapshotted before cleanup and compared after full release, preserving the orphan row, status, accounting and outbox. SQL observation confirms capture issued no writes. Cursor remains absent; cause acknowledgement generations remain zero; applied scopes remain empty. The immediate route observer checks completion/cause state unchanged. Attempt/native/capture/candidate references clear; no finish permit or retirement appears. No network call occurs. These assertions execute in the test body; fixture teardown supplies no native recovery.

## Static checks

```sh
.venv/bin/ruff check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_owned_route_empty_released.py
.venv/bin/ruff format --check apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py tests/integration/search/test_search_owned_route_empty_released.py
MYPYPATH=apps/core/src:packages/contracts/src:packages/privacy_atomic/src:packages/testing/src .venv/bin/mypy --follow-imports=silent apps/core/src/tuntun_core/adapters/sqlcipher/search_status_repository.py
```

| Check | Handle/chunk | Exit | Result |
| --- | --- | --- | --- |
| Initial two-file Ruff lint | cde403 | 0 | All checks passed |
| Initial format check | 4edd21 | 1 | New test expression wrapping and string concatenation needed formatting |
| Repository mypy | session81730 / terminal4310bb | 0 | Success: no issues found in 1 source file |
| Format new test | 8d89f9 | 0 | 1 file reformatted |
| Final two-file Ruff lint | 9381c9 | 0 | All checks passed |
| Final two-file format check | cd8d44 | 0 | 2 files already formatted |

Formatting command:

```sh
.venv/bin/ruff format tests/integration/search/test_search_owned_route_empty_released.py
```

All pytest invocations report the existing `LangChainPendingDeprecationWarning` about `allowed_objects`; output is not claimed warning-free. Mypy reports the existing unused configuration section note for `LocalAuthentication`. No environment/dependency changes were made.

## Baseline, self-review and handback

Root's earlier combined 650-case run (session 7448, terminal dbc36e) exited 1: 635 passed / 15 failed / 1 warning in 245.09s; root confirmed all 15 failing names matched its earlier baseline and all 20 frozen source hashes matched cc3973. This narrow correction does not claim to fix those Gate B/D project gaps. Per root's scope, the long native/consumer suite was not repeated.

Self-review checked both full before-relative diffs: production adds only the absence predicate; test adds imports and the two-case test; existing tests are unchanged. The rejected source is tied to exactly the admitted turn. Receipt payload validity is immaterial beyond satisfying the database's JSON constraint. Observers call real methods and preserve actual error/outcome identity. No unresolved correctness concern was found in this bounded fix.

All spawned runtime sessions are terminal: 10626, 20034, 86049, 58693, 81730, 41191. No live handle remains. No children, Git mutations, network/provider/Reachy/VPN/installed-database/credential operations were performed.

Exclusive ownership of both source/test files and all Python/test/static runtime is returned to root upon delivery of this frozen report. Root's independent review and any fresh verification follow. Full Phase 1, historical/consent removal and receipt/terminal completion remain open.
