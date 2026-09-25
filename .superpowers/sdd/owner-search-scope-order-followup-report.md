# Owner Search returned-row scope/order follow-up report

Date: 2026-09-22

## Scope and outcome

This bounded follow-up changes only
`tests/integration/storage/test_owner_search_views.py` and the named follow-up
artifacts. It adds direct real-reader regression proof for M1 from
`owner-search-final-independent-review.md`. No production source, contract,
manifest, prior ledger, or final review was edited. No production defect was
found.

The added parameterized test supplies 12 cases:

- profile and backup enumeration independently;
- wrong-household scope, duplicate ordering, and reversed ordering independently;
- an unknown no-match query and the valid normalized-empty query (`"   "`)
  independently.

Each case uses the real sole-owner authority, real async UoW worker, real SQL
enumeration, real rollback/exit, and rows originally read from the scratch
database. A wrapper is installed only at the applicable `LIMIT 17` or `LIMIT 257`
enumeration SQL seam; every auth and unrelated SQL call delegates unchanged. The
wrapper closes the actual underlying cursor in the production `finally` path.

The oracles establish that validation happens before filtering or empty return:

- no result or partial success is returned;
- the public exception is exactly `PermissionError("owner_search_unavailable")`;
- its direct cause is exactly `ValueError` with the applicable message:
  `invalid profile metadata scope or time`, `search profile order mismatch`,
  `search backup household mismatch`, or `search backup order mismatch`;
- the injected cursor and actual underlying cursor are closed;
- one actual rollback occurs and factory ownership is released;
- after the bounded monkeypatch context restores only the injection, a subsequent
  unmodified real read succeeds and ownership is released again.

This is post-implementation guard coverage. There is intentionally no fabricated
new production RED and no production guard was removed or altered.

## Baseline and exact hashes

The required starting identities matched before editing:

```text
1cb8a616e17ad9bc67749f421265045003b903f046ae0f2e7cb1435d7f53ac12  tests/integration/storage/test_owner_search_views.py
503a8e3e5628f66fafad8fd8102f413d0fae355c4b8a5e4dcad34156db06a19a  .superpowers/sdd/owner-search-final-independent-review.md
```

The exact before-copy was created through `apply_patch`, compared byte-for-byte,
and retains the baseline test hash:

```text
1cb8a616e17ad9bc67749f421265045003b903f046ae0f2e7cb1435d7f53ac12  .superpowers/sdd/owner-search-scope-order-before.py
```

Final frozen test hash after the last format-only patch:

```text
118106bc62a8b0ad8ae495cf80e0e3e0e04c6ce97f0ffaeaf409ae0a6ea6f56a  tests/integration/storage/test_owner_search_views.py
```

The final-input manifest itself remains:

```text
38305e8f50f217a31ad0dbb7bd2f94d7d6c401ea43f01fe8dcc4b23bdbb63cd2  .superpowers/sdd/owner-search-final-inputs.sha256
```

All 40 manifest paths other than the intentionally changed test verified `OK`
with:

```bash
awk '$2 != "tests/integration/storage/test_owner_search_views.py"' \
  .superpowers/sdd/owner-search-final-inputs.sha256 | shasum -a 256 -c -
```

The three directly relevant production hashes remain unchanged:

```text
927f7f9da750bbf0392274b20e9d63024fefa663dc7ed5b9df4d37da2846be37  apps/core/src/tuntun_core/adapters/sqlcipher/owner_metadata_snapshots.py
63a29da1fe9b17337e03aa9a5de0b97ebee109d38b99dd1192e1a54cacea8867  apps/core/src/tuntun_core/adapters/sqlcipher/owner_backup_snapshots.py
fa20b500a0f0014ae5a0bdbcb7274372f94a6c9ee2f95b1653d455f90f5e1661  apps/core/src/tuntun_core/adapters/sqlcipher/owner_search_views.py
```

## Runtime and static evidence

The first focused attempt used a tab/newline whitespace fixture. Six no-match
cases passed, while the six whitespace cases failed before reaching the reader
because `OwnerSearchFilter` correctly rejects control characters. Handle `28492`
terminated exit 1 with `6 failed, 6 passed, 1 warning in 4.39s`. This was a test
fixture error, not a production fault. The fixture alone was corrected to the
already accepted spaces-only normalized-empty query.

Focused 12-case command:

```bash
.venv/bin/python -m pytest \
  tests/integration/storage/test_owner_search_views.py::test_returned_search_rows_reject_scope_and_order_before_filtering \
  -q --tb=short
```

Handle `34837`, final chunk `702814`, exit 0:

```text
12 passed, 1 warning in 5.32s
```

Full updated storage module command:

```bash
.venv/bin/python -m pytest tests/integration/storage/test_owner_search_views.py \
  -q --tb=short
```

Handle `80448`, final chunk `e2fd1e`, exit 0:

```text
66 passed, 1 warning in 28.59s
```

Scoped static commands on the final formatted test bytes:

```bash
.venv/bin/ruff check tests/integration/storage/test_owner_search_views.py
.venv/bin/ruff format --check tests/integration/storage/test_owner_search_views.py
```

Terminal results:

```text
c3a343  exit 0  All checks passed!
afa794  exit 0  1 file already formatted
```

All pytest runs report only the inherited
`LangChainPendingDeprecationWarning` from
`.venv/lib/python3.12/site-packages/langgraph/checkpoint/base/__init__.py:17`.
No new warning was introduced or suppressed.

## Exact 21-module frozen final union

Command, copied from the released final-gate brief with
`tests/contract/test_dependency_direction.py` appended and no deselections:

```bash
.venv/bin/python -m pytest tests/unit/api/test_owner_search_projection.py tests/contract/test_owner_search_catalog.py tests/integration/storage/test_owner_search_views.py tests/integration/test_owner_search_http.py tests/unit/api/test_owner_read_composition.py tests/unit/api/test_owner_profile_composition.py tests/integration/storage/test_owner_read_runtime.py tests/integration/storage/test_owner_profile_results.py tests/integration/storage/test_owner_profile_mutations.py tests/integration/storage/test_owner_memory_mutations.py tests/integration/test_owner_approval_http.py tests/integration/test_owner_overview_http.py tests/integration/test_owner_offline_http.py tests/integration/test_owner_privacy_http.py tests/integration/test_owner_reachy_access_http.py tests/integration/test_owner_provider_budget_http.py tests/integration/api/test_owner_app_composition.py tests/contract/test_owner_admin_dtos.py tests/integration/storage/test_owner_metadata_views.py tests/integration/storage/test_owner_backup_views.py tests/contract/test_dependency_direction.py -q --tb=short
```

Handle `40969`, initial chunk `04ef23`, final chunk `ff23e8`, exit 0:

```text
551 passed, 1 warning in 236.59s (0:03:56)
```

The sole warning is the same inherited `LangChainPendingDeprecationWarning`
recorded above. The frozen test and all consumed manifest inputs remained
untouched throughout the gate.

## Acceptance boundary and handoff

The exact union is terminal green. Root reports that the independent source-only
follow-up review is complete with C0/I0/M0 (`c31af8b2`, fully read `cc1ff1`), so
the requested M1 source-proof gap is closed. This does not authorize or imply
browser, full Search, home, Phase 1, merge, release, installation, or live-system
acceptance. Node and prior production typing/OpenAPI evidence were not rerun
because their inputs are unchanged, as required.
